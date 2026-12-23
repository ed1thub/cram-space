import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event
from unittest import TestCase as Assertions
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.db import connection, transaction
from django.test import Client, SimpleTestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Booking, ReleaseEvent

from .forms import RoomForm
from .models import Room, Slot


class LibraryBookingContentionTests(SimpleTestCase):
    def test_small_party_booking_waits_for_pod_cancellation(self):
        self.run_file_database_probe("prove_pod_cancellation_wins")

    def test_concurrent_type_reservations_and_claims(self):
        self.run_file_database_probe("prove_grouped_booking_contention")

    def test_concurrent_room_registration_returns_a_form_error(self):
        self.run_file_database_probe("prove_room_registration_contention")

    def run_file_database_probe(self, function):
        # Django's shared in-memory test database does not wait on a competing writer.
        with TemporaryDirectory() as directory:
            database = Path(directory) / "contention.sqlite3"
            result = subprocess.run(
                [
                    sys.executable, "manage.py", "shell", "-c",
                    f"from rooms.test_library_booking_contention import {function}; {function}()",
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
    reserve = reverse("bookings:confirm-type")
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
                return client.post(reserve, {
                    "campus": "M", "date": day.isoformat(), "start_hour": 14, "party_size": 2,
                    "room_type": "squad", "action": "reserve", "confirmation_token": uuid4(),
                }, HTTP_HOST="127.0.0.1").status_code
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


def concurrent_posts(requests):
    barrier = Barrier(len(requests))

    def post(request):
        client, url, data = request
        try:
            barrier.wait(timeout=10)
            return client.post(url, data, HTTP_HOST="127.0.0.1")
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=len(requests)) as executor:
        return list(executor.map(post, requests))


def prove_grouped_booking_contention():
    check = Assertions()
    call_command("migrate", verbosity=0, interactive=False)
    students = Group.objects.create(name="Student")
    staff = Group.objects.create(name="Staff")
    users = [User.objects.create_user(username=f"type_contention_{index}") for index in range(3)]
    for user in users:
        user.groups.add(students)
    employee = User.objects.create_user(username="type_contention_staff")
    employee.groups.add(staff)
    zone = ZoneInfo("Australia/Melbourne")
    day = timezone.localdate(timezone=zone) + timedelta(days=1)
    start = datetime.combine(day, time(11), tzinfo=zone)
    pod_a = Room.objects.create(library_code="ML-01", name="ML-01", location="Library", capacity=2)
    pod_b = Room.objects.create(library_code="ML-02", name="ML-02", location="Library", capacity=2)

    def create_slot(room, hour):
        begins = start.replace(hour=hour)
        return Slot.objects.create(room=room, starts_at=begins, ends_at=begins + timedelta(hours=1))

    single = create_slot(pod_a, 11)
    create_slot(pod_a, 12)
    create_slot(pod_b, 12)
    released_slot = create_slot(pod_a, 17)
    first, second, duplicate_session = Client(), Client(), Client()
    first.force_login(users[0])
    second.force_login(users[1])
    duplicate_session.force_login(users[0])
    url = reverse("bookings:confirm-type")
    criteria = {"campus": "M", "date": day.isoformat(), "party_size": 1, "room_type": "pod", "start_hour": 11, "action": "reserve"}
    responses = concurrent_posts([
        (first, url, {**criteria, "confirmation_token": uuid4()}),
        (second, url, {**criteria, "confirmation_token": uuid4()}),
    ])
    check.assertCountEqual([response.status_code for response in responses], [302, 409])
    check.assertEqual(Booking.objects.active().filter(slot=single).count(), 1)

    repeated = {**criteria, "start_hour": 12, "confirmation_token": uuid4()}
    responses = concurrent_posts([(first, url, repeated), (duplicate_session, url, repeated)])
    check.assertEqual([response.status_code for response in responses], [302, 302])
    check.assertEqual(responses[0].url, responses[1].url)
    check.assertEqual(Booking.objects.active().filter(slot__starts_at=start.replace(hour=12)).count(), 1)

    original = Booking.objects.create(slot=released_slot, student=users[2], status=Booking.Status.RELEASED, party_size=1)
    released_at = released_slot.starts_at + timedelta(minutes=15)
    claim_time = released_at + timedelta(minutes=5)
    with patch("django.db.models.fields.timezone.now", return_value=released_at):
        event = ReleaseEvent.objects.create(booking=original, released_by=employee, reason="Vacant")
    claim = {**criteria, "start_hour": 17, "action": "claim"}
    with patch("bookings.views.now", return_value=claim_time), patch(
        "django.db.models.fields.timezone.now", return_value=claim_time,
    ):
        responses = concurrent_posts([
            (first, url, {**claim, "confirmation_token": uuid4()}),
            (second, url, {**claim, "confirmation_token": uuid4()}),
        ])
    check.assertCountEqual([response.status_code for response in responses], [302, 409])
    winner = Booking.objects.active().get(slot=released_slot)
    check.assertEqual(winner.status, Booking.Status.CHECKED_IN)
    check.assertEqual(winner.checked_in_at, claim_time)
    check.assertEqual(winner.slot.ends_at, start.replace(hour=18))
    original.refresh_from_db()
    event.refresh_from_db()
    check.assertEqual(original.status, Booking.Status.RELEASED)
    check.assertEqual(event.released_at, released_at)
    check.assertEqual(ReleaseEvent.objects.filter(booking=original).count(), 1)


def prove_room_registration_contention():
    check = Assertions()
    call_command("migrate", verbosity=0, interactive=False)
    staff = Group.objects.create(name="Staff")
    clients = []
    for index in range(2):
        user = User.objects.create_user(username=f"room_contention_staff_{index}")
        user.groups.add(staff)
        client = Client()
        client.force_login(user)
        clients.append(client)
    validated = Barrier(2)
    original_validate = RoomForm.is_valid

    def validate(form):
        valid = original_validate(form)
        check.assertTrue(valid, form.errors)
        validated.wait(timeout=10)
        return valid

    url = reverse("rooms:staff-room-add")
    data = {"library_code": "ML-01", "name": "Pod", "location": "Library"}
    with patch.object(RoomForm, "is_valid", validate):
        responses = concurrent_posts([(client, url, data) for client in clients])
    check.assertCountEqual([response.status_code for response in responses], [302, 200])
    rejected = next(response for response in responses if response.status_code == 200)
    check.assertIn(b"This library room code is already registered.", rejected.content)
    check.assertEqual(Room.objects.filter(library_code="ML-01").count(), 1)
