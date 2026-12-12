import json
import os
from datetime import datetime, time, timedelta
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from unittest.mock import patch
from urllib.error import URLError
from urllib.request import urlopen


BASE_URL = "http://127.0.0.1:8039"
DEMO_PASSWORD = "T19-example-only-pass-710"
RELEASE_REASON = "Room vacant on inspection."
sys.path.insert(0, str(Path.cwd()))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"


def setup(db_path):
    import django
    from config import settings

    settings.DATABASES["default"]["NAME"] = db_path
    django.setup()


def serve(db_path, clock_path):
    setup(db_path)
    from django.core.management import call_command
    from django.db.models import DateTimeField, Value
    from django.utils import timezone
    from bookings import views as booking_views
    from rooms import availability, views as room_views

    def clock():
        return datetime.fromisoformat(clock_path.read_text(encoding="ascii"))

    def db_clock():
        return Value(clock(), output_field=DateTimeField())

    booking_views.Now = room_views.Now = db_clock
    booking_views.now = availability.now = timezone.now = clock
    call_command("runserver", BASE_URL.removeprefix("http://"), use_reloader=False)


def wait_for_server(process):
    deadline = monotonic() + 20
    while process.poll() is None and monotonic() < deadline:
        try:
            with urlopen(BASE_URL + "/accounts/login/", timeout=1):
                return
        except URLError:
            sleep(0.2)
    raise RuntimeError("Local test server did not start")


def verify(evidence):
    from django import get_version
    from django.core.management import call_command
    from django.db import connection
    from django.utils import timezone
    from bookings.models import Booking, ReleaseEvent
    from rooms.models import Room, Slot

    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    print(f"Checkout {revision} on {platform.system()} {platform.release()}", flush=True)
    print(f"Python {platform.python_version()}, Django {get_version()}, SQLite {sqlite3.sqlite_version}", flush=True)
    call_command("migrate", verbosity=0)
    call_command("seed_rooms")
    with patch("accounts.management.commands.seed_accounts.getpass", return_value=DEMO_PASSWORD):
        call_command("seed_accounts")

    day = timezone.localdate() + timedelta(days=1)
    starts = timezone.make_aware(datetime.combine(day, time(10)))
    slots = {
        key: Slot.objects.get(room__name=name, starts_at=starts).pk
        for key, name in (
            ("checkIn", "Study Room A"),
            ("noShow", "Study Room B"),
            ("race", "Study Room C"),
        )
    }
    clock_path = Path(connection.settings_dict["NAME"]).with_name("clock.txt")
    clock_path.write_text((starts - timedelta(minutes=5)).isoformat(), encoding="ascii")
    env = dict(os.environ, BN332_T19_DEMO_PASSWORD=DEMO_PASSWORD)
    with (evidence / "server.log").open("w", encoding="utf-8") as log:
        server = subprocess.Popen(
            [sys.executable, __file__, "--serve", str(connection.settings_dict["NAME"]), str(clock_path)],
            stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            wait_for_server(server)
            subprocess.run(
                ["node", str(Path(__file__).with_name("smoke.cjs")), BASE_URL, str(clock_path),
                 str(evidence), json.dumps(slots)],
                env=env, check=True,
            )
        finally:
            server.terminate()
            server.wait(timeout=15)

    assert Room.objects.count() == 6
    assert Slot.objects.count() == 281
    future = Slot.objects.get(room__name="T19 demo room")
    assert future.room.capacity == 10
    assert not future.is_blocked and future.starts_at == starts + timedelta(hours=1)
    demo_bookings = list(future.bookings.order_by("id"))
    assert [(b.student.username, b.status) for b in demo_bookings] == [
        ("student_demo", Booking.Status.CANCELLED), ("student_demo_2", Booking.Status.RESERVED),
    ]
    assert demo_bookings[0].cancelled_at == starts - timedelta(minutes=5)
    checked_in = Booking.objects.get(slot_id=slots["checkIn"])
    assert checked_in.status == Booking.Status.CHECKED_IN
    assert checked_in.checked_in_at == starts + timedelta(minutes=14, seconds=59, milliseconds=999)
    assert ReleaseEvent.objects.count() == 2
    for key in ("noShow", "race"):
        original = Booking.objects.get(slot_id=slots[key], status=Booking.Status.RELEASED)
        claim = Booking.objects.active().get(slot=original.slot)
        assert original.student.username == "student_demo" and claim.student_id != original.student_id
        assert claim.status == Booking.Status.CHECKED_IN
        assert claim.checked_in_at == starts + timedelta(minutes=20)
        assert claim.slot.ends_at == starts + timedelta(hours=1)
        assert original.release_event.released_by.username == "staff_demo"
        assert original.release_event.released_at == starts + timedelta(minutes=15)
        assert original.release_event.reason == RELEASE_REASON

    with connection.cursor() as cursor:
        cursor.execute("PRAGMA integrity_check")
        assert cursor.fetchone() == ("ok",)
    rows = [
        {"slot": b.slot_id, "student": b.student.username, "status": b.status,
         "ends_at": b.slot.ends_at.isoformat(),
         "checked_in_at": b.checked_in_at.isoformat() if b.checked_in_at else None,
         "cancelled_at": b.cancelled_at.isoformat() if b.cancelled_at else None}
        for b in Booking.objects.select_related("student", "slot").order_by("pk")
    ]
    audits = [
        {"booking": event.booking_id, "staff": event.released_by.username,
         "released_at": event.released_at.isoformat(), "reason": event.reason}
        for event in ReleaseEvent.objects.select_related("released_by").order_by("pk")
    ]
    (evidence / "persisted-state.json").write_text(
        json.dumps({"bookings": rows, "release_events": audits, "integrity": "ok"}, indent=2) + "\n",
        encoding="utf-8",
    )
    print("SQLite integrity ok. Seven booking rows, two Staff audit records and original slot end times verified.", flush=True)
    assert len(rows) == 7
    print("T-19 browser and database checks passed.", flush=True)


if sys.argv[1] == "--serve":
    serve(Path(sys.argv[2]), Path(sys.argv[3]))
else:
    evidence = Path(sys.argv[1]).resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="bn332-t19-db-") as folder:
        setup(Path(folder) / "test.sqlite3")
        try:
            verify(evidence)
        finally:
            from django.db import connections
            connections.close_all()
