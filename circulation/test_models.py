from datetime import UTC, datetime, timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from bookings.models import Booking
from config import t19_demo
from rooms.models import Room, Slot

from . import clock, policy
from .models import BookCopy, BookHold, BookLoan, BookTitle


class ModelTests(TestCase):
    def setUp(self):
        self.student = get_user_model().objects.create_user("reader")
        self.title = BookTitle.objects.create(
            catalogue_code="FIC-01", title="Fictional title", author="Author", subject="Study"
        )
        self.copy = BookCopy.objects.create(title=self.title, code="M-1", campus="M", location="Shelf")
        self.at = datetime(2027, 3, 25, 2, tzinfo=UTC)

    def rejects(self, model, **values):
        with self.assertRaises(IntegrityError), transaction.atomic():
            model.objects.create(**values)

    def test_copy_code_unique(self):
        self.rejects(BookCopy, title=self.title, code=self.copy.code, campus="S", location="Shelf")

    def test_one_active_loan_per_copy(self):
        values = dict(student=self.student, copy=self.copy, checked_out_at=self.at,
                      due_at=self.at + timedelta(days=14))
        loan = BookLoan.objects.create(**values)
        self.rejects(BookLoan, **values)
        loan.returned_at = self.at
        loan.save()
        BookLoan.objects.create(**values)

    def test_one_ready_hold_per_copy(self):
        values = dict(title=self.title, campus="M", copy=self.copy, status=BookHold.Status.READY,
                      requested_at=self.at, ready_at=self.at, expires_at=self.at + timedelta(hours=48))
        hold = BookHold.objects.create(student=self.student, **values)
        other = get_user_model().objects.create_user("other")
        self.rejects(BookHold, student=other, **values)
        hold.status = BookHold.Status.CANCELLED
        hold.closed_at = self.at
        hold.save()
        BookHold.objects.create(student=other, **values)

    def test_one_active_hold_per_student_title_campus(self):
        values = dict(student=self.student, title=self.title, campus="M", requested_at=self.at)
        hold = BookHold.objects.create(**values)
        self.rejects(BookHold, **values)
        hold.status = BookHold.Status.CANCELLED
        hold.closed_at = self.at
        hold.save()
        BookHold.objects.create(**values)

    def test_invalid_state_renewal_count_and_deadline(self):
        self.rejects(BookCopy, title=self.title, code="INVALID", campus="M", location="Shelf", status="bad")
        values = dict(student=self.student, copy=self.copy, checked_out_at=self.at)
        self.rejects(BookLoan, **values, due_at=self.at)
        self.rejects(BookLoan, **values, due_at=self.at + timedelta(days=14), renewal_count=2)
        self.rejects(BookHold, student=self.student, title=self.title, campus="M",
                     status=BookHold.Status.READY, requested_at=self.at)
        loan = BookLoan.objects.create(**values, due_at=policy.loan_due_at(self.at, "M"))
        self.assertTrue(timezone.is_aware(BookLoan.objects.get(pk=loan.pk).due_at))

    def test_seed_repeated_preserves_metadata_and_status(self):
        call_command("seed_books", stdout=StringIO())
        title = BookTitle.objects.get(catalogue_code="DEMO-001")
        title.title = "Edited title"
        title.save()
        copy = title.copies.first()
        copy.status = BookCopy.Status.UNAVAILABLE
        copy.save()
        counts = (BookTitle.objects.count(), BookCopy.objects.count())
        call_command("seed_books", stdout=StringIO())
        self.assertEqual(counts, (BookTitle.objects.count(), BookCopy.objects.count()))
        title.refresh_from_db()
        copy.refresh_from_db()
        self.assertEqual(title.title, "Edited title")
        self.assertEqual(copy.status, BookCopy.Status.UNAVAILABLE)


class PolicyTests(TestCase):
    def test_calendar_days_across_daylight_saving(self):
        start = datetime(2027, 3, 25, 2, tzinfo=UTC)
        due = policy.loan_due_at(start, "M")
        self.assertEqual(due.astimezone(UTC) - start, timedelta(days=14, hours=1))
        self.assertEqual(policy.renewal_due_at(due, "M").hour, due.hour)

    def test_session_boundaries(self):
        start = datetime(2027, 1, 5, 0, tzinfo=UTC)
        room = Room.objects.create(name="Pod", location="Library", capacity=2, library_code="ML-01")
        slot = Slot.objects.create(room=room, starts_at=start, ends_at=start + timedelta(hours=1))
        booking = Booking.objects.create(slot=slot, student=get_user_model().objects.create_user("reader"))
        self.assertFalse(policy.session_window(booking, start - timedelta(hours=24, seconds=1)))
        self.assertTrue(policy.session_window(booking, start - timedelta(hours=24)))
        self.assertTrue(policy.session_window(booking, start + timedelta(minutes=14)))
        self.assertFalse(policy.session_window(booking, start + timedelta(minutes=15)))
        booking.status = Booking.Status.CHECKED_IN
        self.assertTrue(policy.session_window(booking, start + timedelta(minutes=15)))
        self.assertFalse(policy.session_window(booking, slot.ends_at))

    def test_guarded_clock(self):
        at = datetime(2027, 1, 5, 0, tzinfo=UTC)
        with patch("config.t19_demo.read_clock", return_value=at) as read:
            self.assertTrue(timezone.is_aware(clock.now()))
            read.assert_not_called()
            with patch.object(clock, "database_path", return_value=str(t19_demo.DEMO_DATABASE)):
                self.assertEqual(clock.now(), at)
                read.return_value = at.replace(tzinfo=None)
                with self.assertRaises(ValueError):
                    clock.now()
                read.side_effect = FileNotFoundError
                with self.assertRaises(FileNotFoundError):
                    clock.now()
