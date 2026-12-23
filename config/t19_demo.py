"""Run the timed T-19 walkthrough in its dedicated Docker project."""

import argparse
import os
from datetime import datetime, time, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import django
from django.core.management import call_command
from django.db.models import DateTimeField, Value
from django.db.models.functions import Now
from django.utils import timezone

DEMO_DATABASE = Path("/t19/demo.sqlite3")
CLOCK_FILE = DEMO_DATABASE.with_name("clock.txt")
PHASES = {
    "reserve": time(9, 55),
    "check-in": time(10, 5),
    "release": time(10, 15),
    "claim": time(10, 20),
}


def read_clock():
    return datetime.fromisoformat(CLOCK_FILE.read_text(encoding="utf-8"))


def write_clock(instant):
    with TemporaryDirectory(dir=CLOCK_FILE.parent) as directory:
        pending = Path(directory) / CLOCK_FILE.name
        pending.write_text(instant.isoformat(), encoding="utf-8")
        pending.replace(CLOCK_FILE)


def advance_clock(phase):
    current = read_clock()
    target = datetime.combine(current.date(), PHASES[phase], current.tzinfo)
    if target < current:
        raise ValueError("Use a fresh T-19 Compose project to start another walkthrough.")
    write_clock(target)


def sqlite_now(_expression, compiler, connection, **extra_context):
    return compiler.compile(Value(read_clock(), output_field=DateTimeField()))


def serve():
    if not CLOCK_FILE.exists():
        start = timezone.now()
        demo_day = timezone.localdate(start) + timedelta(days=1)
        with patch.object(timezone, "now", return_value=start):
            call_command("seed_rooms")
        write_clock(timezone.make_aware(datetime.combine(demo_day, PHASES["reserve"])))
    print(f"T-19 Melbourne clock: {read_clock().isoformat()}", flush=True)

    # The booking views use both Python time and SQLite time for eligibility checks.
    with (
        patch.object(timezone, "now", read_clock),
        patch("bookings.views.now", read_clock),
        patch("rooms.availability.now", read_clock),
        patch.object(Now, "as_sqlite", sqlite_now),
    ):
        call_command("runserver", "0.0.0.0:8000", use_reloader=False, insecure_serving=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("serve", "status", *PHASES))
    args = parser.parse_args()
    if os.environ.get("CRAM_SPACE_SQLITE_PATH") != str(DEMO_DATABASE):
        parser.error("Run this command in the dedicated compose.t19.yaml service.")

    if args.action == "serve":
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        django.setup()
        serve()
        return

    if not CLOCK_FILE.exists():
        parser.error("Start the T-19 Docker service before using its clock.")
    if args.action != "status":
        try:
            advance_clock(args.action)
        except ValueError as error:
            parser.error(str(error))
    print(f"T-19 Melbourne clock: {read_clock().isoformat()}")


if __name__ == "__main__":
    main()
