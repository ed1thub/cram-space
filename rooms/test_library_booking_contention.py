import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase as Assertions
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.db import connection, transaction
from django.test import Client, SimpleTestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Booking

from .models import Room, Slot


class LibraryBookingContentionTests(SimpleTestCase):
    def test_small_party_booking_waits_for_pod_cancellation(self):
        # Django's shared in-memory test database does not wait on a competing writer.
        with TemporaryDirectory() as directory:
            database = Path(directory) / "contention.sqlite3"
            result = subprocess.run(
                [
                    sys.executable, "manage.py", "shell", "-c",
                    "from rooms.test_library_booking_contention import "
                    "prove_pod_cancellation_wins; prove_pod_cancellation_wins()",
                ],
                cwd=Path(__file__).resolve().parents[1],
                env={**os.environ, "CRAM_SPACE_SQLITE_PATH": str(database)},
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def prove_pod_cancellation_wins():
    check = Assertions()
    call_command("migrate", verbosity=0, interactive=False)
    students, _ = Group.objects.get_or_create(name="Student")
    holder = User.objects.create_user(username="contention_pod_holder")
    claimant = User.objects.create_user(username="contention_squad_claimant")
    holder.groups.add(students)
    claimant.groups.add(students)
    melbourne = ZoneInfo("Australia/Melbourne")
    day = timezone.localdate(timezone.now(), melbourne) + timedelta(days=1)
    starts_at = datetime.combine(day, time(14), tzinfo=melbourne)

    for number in range(1, 9):
        code = f"ML-{number:02d}"
        room = Room.objects.create(
            library_code=code, name=code, location="Library",
            capacity=2 if number < 8 else 4,
        )
        slot = Slot.objects.create(
            room=room, starts_at=starts_at, ends_at=starts_at + timedelta(hours=1),
        )
        if number < 8:
            Booking.objects.create(slot=slot, student=holder, party_size=1)

    last_pod = Booking.objects.get(slot__room__library_code="ML-07")
    squad = Slot.objects.get(room__library_code="ML-08")
    client = Client()
    client.force_login(claimant)
    reserve = reverse("bookings:reserve", args=[squad.pk])
    feed = client.get(reverse("availability-api"), {
        "date": day.isoformat(), "party_size": 2, "campus": "M",
    }, HTTP_HOST="127.0.0.1")
    check.assertEqual(feed.status_code, 200)
    check.assertEqual([(entry["room_type"], entry["reserve_count"]) for entry in feed.json()["slots"]
                       if "reserve" in entry["eligible_actions"]], [("squad", 1)])

    writer_attempted = Event()

    def watch_transaction(execute, sql, params, many, context):
        if sql == "BEGIN IMMEDIATE":
            writer_attempted.set()
        return execute(sql, params, many, context)

    def reserve_from_second_connection():
        try:
            with connection.execute_wrapper(watch_transaction):
                return client.post(reserve, {"party_size": 2}, HTTP_HOST="127.0.0.1").status_code
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=1) as executor:
        with transaction.atomic():
            Booking.objects.filter(pk=last_pod.pk).update(
                status=Booking.Status.CANCELLED, cancelled_at=timezone.now(),
            )
            reservation = executor.submit(reserve_from_second_connection)
            check.assertTrue(writer_attempted.wait(10), "Squad request did not reach its writer lock.")
        check.assertEqual(reservation.result(timeout=15), 409)

    last_pod.refresh_from_db()
    check.assertEqual(last_pod.status, Booking.Status.CANCELLED)
    check.assertFalse(Booking.objects.filter(slot=squad).exists())
