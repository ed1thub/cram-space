"""File-backed SQLite writer races using independent connections."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase as Assertions
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.db import connection, connections
from django.db.models import DateTimeField, Value
from django.db.models.functions import Now
from django.test import SimpleTestCase

from bookings.models import Booking, ReleaseEvent
from bookings.views import record_no_show_release
from rooms.models import Room, Slot

from . import services
from .models import BookCopy, BookHold, BookLoan, BookTitle, CirculationEvent


class CirculationContentionTests(SimpleTestCase):
    def run_probe(self, name):
        with TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "manage.py", "shell", "-c",
                 f"from circulation.test_contention import {name}; {name}()"],
                cwd=Path(__file__).resolve().parents[1],
                env={**os.environ, "CRAM_SPACE_SQLITE_PATH": str(Path(directory) / "circulation.sqlite3")},
                capture_output=True, text=True, timeout=45, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_competing_checkouts_and_last_copy_readiness(self):
        self.run_probe("prove_copy_contention")

    def test_global_loan_limit_and_ready_hold_protection(self):
        self.run_probe("prove_loan_limit")

    def test_checkout_vs_room_release(self):
        self.run_probe("prove_checkout_vs_release")

    def test_return_and_allocation_fifo(self):
        self.run_probe("prove_return_vs_allocation")

    def test_concurrent_confirmation_replay(self):
        self.run_probe("prove_replay")


def setup_probe():
    call_command("migrate", verbosity=0, interactive=False)
    students = Group.objects.create(name="Student")
    staff_group = Group.objects.create(name="Staff")
    a = User.objects.create_user("reader-a")
    b = User.objects.create_user("reader-b")
    staff = User.objects.create_user("staff")
    a.groups.add(students)
    b.groups.add(students)
    staff.groups.add(staff_group)
    title = BookTitle.objects.create(catalogue_code="FIC-01", title="Test title", author="Fictional", subject="Study")
    return Assertions(), a, b, staff, title


def copy_at(title, code, campus="M"):
    return BookCopy.objects.create(title=title, code=code, campus=campus, location="Shelf")


def request(student, title, campus="M", **kwargs):
    return services.request_hold(student, title.pk, campus, request_token=uuid4(), **kwargs)


def checkout(staff, student, copy, **kwargs):
    return services.checkout(staff, student.pk, copy.pk, confirmation_token=uuid4(), **kwargs)


def race(first, second):
    barrier = Barrier(2)

    def run(action):
        try:
            barrier.wait(10)
            return ("ok", action())
        except services.CirculationError as error:
            return ("conflict", str(error))
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(run, action) for action in (first, second)]
        return [future.result(timeout=25) for future in futures]


def integrity(check):
    check.assertEqual(connection.cursor().execute("PRAGMA integrity_check").fetchone(), ("ok",))
    for copy in BookCopy.objects.all():
        active_loans = copy.loans.filter(returned_at__isnull=True).count()
        ready_holds = copy.holds.filter(status=BookHold.Status.READY).count()
        check.assertLessEqual(active_loans + ready_holds, 1)
        check.assertEqual(active_loans, int(copy.status == BookCopy.Status.ON_LOAN))
        check.assertEqual(ready_holds, int(copy.status == BookCopy.Status.HELD))


def one_success(check, results):
    check.assertCountEqual([result[0] for result in results], ["ok", "conflict"])


def prove_copy_contention():
    check, a, b, staff, title = setup_probe()
    copy = copy_at(title, "M-only")
    one_success(check, race(lambda: checkout(staff, a, copy), lambda: checkout(staff, b, copy)))
    loan = BookLoan.objects.get(copy=copy, returned_at__isnull=True)
    check.assertEqual(CirculationEvent.objects.filter(kind=CirculationEvent.Kind.CHECKOUT).count(), 1)
    services.return_loan(staff, loan.pk)
    oldest = request(a, title)
    younger = request(b, title)
    one_success(check, race(
        lambda: services.mark_hold_ready(staff, oldest.pk, copy.pk),
        lambda: services.mark_hold_ready(staff, younger.pk, copy.pk),
    ))
    oldest.refresh_from_db()
    younger.refresh_from_db()
    check.assertEqual(oldest.status, BookHold.Status.READY)
    check.assertEqual(younger.status, BookHold.Status.WAITING)
    integrity(check)


def prove_loan_limit():
    check, a, _, staff, title = setup_probe()
    for number in range(4):
        checkout(staff, a, copy_at(title, f"BASE-{number}", "M" if number % 2 else "S"))
    melbourne = copy_at(title, "M-LAST")
    sydney = copy_at(title, "S-LAST", "S")
    m_hold = request(a, title, "M")
    s_hold = request(a, title, "S")
    services.mark_hold_ready(staff, m_hold.pk, melbourne.pk)
    services.mark_hold_ready(staff, s_hold.pk, sydney.pk)
    one_success(check, race(
        lambda: checkout(staff, a, melbourne, hold_id=m_hold.pk),
        lambda: checkout(staff, a, sydney, hold_id=s_hold.pk),
    ))
    check.assertEqual(BookLoan.objects.filter(student=a, returned_at__isnull=True).count(), 5)
    check.assertCountEqual(
        BookHold.objects.filter(pk__in=[m_hold.pk, s_hold.pk]).values_list("status", flat=True),
        [BookHold.Status.READY, BookHold.Status.FULFILLED],
    )
    integrity(check)


def prove_checkout_vs_release():
    check, a, _, staff, title = setup_probe()
    copy = copy_at(title, "M-SESSION")
    start = datetime(2027, 1, 5, 0, tzinfo=UTC)
    room = Room.objects.create(name="Pod", location="Library", capacity=2, library_code="ML-01")
    slot = Slot.objects.create(room=room, starts_at=start, ends_at=start + timedelta(hours=1))
    booking = Booking.objects.create(student=a, slot=slot, party_size=1)
    with patch("circulation.clock.now", return_value=start - timedelta(minutes=5)):
        hold = request(a, title, booking_id=booking.pk)
        services.mark_hold_ready(staff, hold.pk, copy.pk)
    at = start + timedelta(minutes=15)

    def sqlite_now(_expression, compiler, connection, **extra):
        return compiler.compile(Value(at, output_field=DateTimeField()))

    with (
        patch("circulation.clock.now", return_value=at),
        patch("django.utils.timezone.now", return_value=at),
        patch.object(Now, "as_sqlite", sqlite_now),
    ):
        results = race(
            lambda: checkout(staff, a, copy, hold_id=hold.pk),
            lambda: record_no_show_release(booking, staff, "Confirmed vacancy"),
        )
    check.assertEqual(results[1], ("ok", True))
    booking.refresh_from_db()
    hold.refresh_from_db()
    check.assertEqual(booking.status, Booking.Status.RELEASED)
    check.assertEqual(ReleaseEvent.objects.filter(booking=booking).count(), 1)
    if results[0][0] == "ok":
        check.assertEqual(hold.status, BookHold.Status.FULFILLED)
        check.assertTrue(BookLoan.objects.filter(hold=hold, returned_at__isnull=True).exists())
        check.assertFalse(hold.events.filter(kind=CirculationEvent.Kind.ROOM_CLOSED).exists())
    else:
        check.assertEqual(hold.status, BookHold.Status.CANCELLED)
        check.assertFalse(BookLoan.objects.filter(hold=hold).exists())
        check.assertEqual(hold.events.filter(kind=CirculationEvent.Kind.ROOM_CLOSED).count(), 1)
    integrity(check)


def prove_return_vs_allocation():
    check, a, b, staff, title = setup_probe()
    copy = copy_at(title, "M-RETURN")
    loan = checkout(staff, a, copy)
    oldest = request(b, title)
    younger = request(a, title)
    results = race(
        lambda: services.return_loan(staff, loan.pk),
        lambda: services.mark_hold_ready(staff, oldest.pk, copy.pk),
    )
    check.assertEqual(results[0][0], "ok")
    if results[1][0] == "conflict":
        services.mark_hold_ready(staff, oldest.pk, copy.pk)
    oldest.refresh_from_db()
    younger.refresh_from_db()
    check.assertEqual(oldest.status, BookHold.Status.READY)
    check.assertEqual(younger.status, BookHold.Status.WAITING)
    check.assertEqual(loan.events.filter(kind=CirculationEvent.Kind.RETURNED).count(), 1)
    integrity(check)


def prove_replay():
    check, a, _, staff, title = setup_probe()
    copy = copy_at(title, "M-REPLAY")
    token = uuid4()

    def confirm():
        return services.checkout(staff, a.pk, copy.pk, confirmation_token=token).pk

    results = race(confirm, confirm)
    check.assertEqual(results[0], results[1])
    check.assertEqual(results[0][0], "ok")
    check.assertEqual(BookLoan.objects.count(), 1)
    loan = BookLoan.objects.get()
    check.assertEqual(loan.events.filter(kind=CirculationEvent.Kind.CHECKOUT).count(), 1)
    services.return_loan(staff, loan.pk)
    token = uuid4()

    def place_request():
        return services.request_hold(a, title.pk, "M", request_token=token).pk

    results = race(place_request, place_request)
    check.assertEqual(results[0], results[1])
    check.assertEqual(results[0][0], "ok")
    check.assertEqual(BookHold.objects.count(), 1)
    check.assertEqual(BookHold.objects.get().events.filter(kind=CirculationEvent.Kind.REQUESTED).count(), 1)
    integrity(check)
