from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from django.core.management import call_command
from django.db import IntegrityError

from .models import BookCopy, BookHold, CirculationEvent
from . import services
from .test_catalogue import CirculationTestCase


class HoldTests(CirculationTestCase):
    def setUp(self):
        self.at = datetime(2027, 1, 5, 0, tzinfo=UTC)
        self.clock = patch("circulation.clock.now", return_value=self.at).start()
        self.addCleanup(patch.stopall)

    def request(self, user=None, campus="M", token=None):
        return services.request_hold(user or self.student, self.title.pk, campus, request_token=token or uuid4())

    def test_waiting_queue_fifo_by_title_and_campus(self):
        first = self.request()
        second = self.request(self.other)
        sydney = self.request(self.other, "S")
        with self.assertRaises(services.CirculationError):
            services.mark_hold_ready(self.staff, second.pk, self.copy.pk)
        self.assertIsNone(first.copy_id)
        ready = services.mark_hold_ready(self.staff, first.pk, self.copy.pk)
        self.assertEqual((ready.copy_id, ready.status), (self.copy.pk, BookHold.Status.READY))
        self.assertEqual(services.mark_hold_ready(self.staff, sydney.pk, self.sydney.pk).copy_id, self.sydney.pk)

    def test_ready_expiry_48h_exact_boundary(self):
        hold = self.request()
        ready = services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        self.assertEqual(ready.expires_at, self.at + timedelta(hours=48))
        self.clock.return_value = ready.expires_at - timedelta(seconds=1)
        self.assertEqual(services.expire_due_holds(), 0)
        self.clock.return_value = ready.expires_at
        self.assertEqual(services.expire_due_holds(), 1)
        hold.refresh_from_db()
        self.copy.refresh_from_db()
        self.assertEqual((hold.status, self.copy.status), (BookHold.Status.EXPIRED, BookCopy.Status.AVAILABLE))

    def test_expiry_idempotent_and_no_get_write(self):
        hold = services.mark_hold_ready(self.staff, self.request().pk, self.copy.pk)
        self.clock.return_value = hold.expires_at
        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.url("my-library")), "Pickup expired")
        hold.refresh_from_db()
        self.assertEqual(hold.status, BookHold.Status.READY)
        call_command("expire_book_holds")
        self.assertEqual(services.expire_due_holds(), 0)
        self.assertEqual(hold.events.filter(kind=CirculationEvent.Kind.EXPIRED).count(), 1)

    def test_cancel_uncollected_only_owner_and_replay(self):
        token = uuid4()
        hold = self.request(token=token)
        self.assertEqual(self.request(token=token).pk, hold.pk)
        with self.assertRaises(services.CirculationError):
            self.request(campus="S", token=token)
        with self.assertRaises(BookHold.DoesNotExist):
            services.cancel_hold(self.other, hold.pk)
        for _ in range(2):
            self.assertEqual(services.cancel_hold(self.student, hold.pk).status, BookHold.Status.CANCELLED)
        self.assertEqual(hold.events.filter(kind="cancelled").count(), 1)
        self.assertEqual(self.request(token=token).status, BookHold.Status.CANCELLED)
        self.assertNotEqual(self.request().pk, hold.pk)

    def test_next_waiting_request_wins_after_return(self):
        loan = services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4())
        waiting = self.request(self.other)
        services.return_loan(self.staff, loan.pk)
        with self.assertRaises(services.CirculationError):
            services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4())
        self.assertEqual(services.mark_hold_ready(self.staff, waiting.pk, self.copy.pk).status, BookHold.Status.READY)

    def test_audit_failure_rolls_back_ready(self):
        hold = self.request()
        with patch("circulation.models.CirculationEvent.objects.create", side_effect=IntegrityError("audit failed")):
            with self.assertRaises(IntegrityError):
                services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        self.copy.refresh_from_db()
        hold.refresh_from_db()
        self.assertEqual((self.copy.status, hold.status), (BookCopy.Status.AVAILABLE, BookHold.Status.WAITING))


    def test_rejected_expired_checkout_commits_expiry(self):
        hold = services.mark_hold_ready(self.staff, self.request().pk, self.copy.pk)
        self.clock.return_value = hold.expires_at
        with self.assertRaises(services.CirculationError):
            services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=hold.pk)
        hold.refresh_from_db()
        self.copy.refresh_from_db()
        self.assertEqual((hold.status, self.copy.status), (BookHold.Status.EXPIRED, BookCopy.Status.AVAILABLE))
        self.assertEqual(hold.events.filter(kind=CirculationEvent.Kind.EXPIRED).count(), 1)
