from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from django.core.management import call_command
from django.db import IntegrityError

from .models import BookCopy, BookHold, BookTitle, CirculationEvent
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


class OverdueQueueTests(CirculationTestCase):
    """An overdue member keeps a place in the queue but cannot hold up anyone else."""

    def setUp(self):
        self.at = datetime(2027, 3, 25, 2, tzinfo=UTC)
        self.clock = patch("circulation.clock.now", return_value=self.at).start()
        self.addCleanup(patch.stopall)
        late_title = BookTitle.objects.create(title="Late", author="A", subject="S", catalogue_code="LATE-1")
        late_copy = BookCopy.objects.create(title=late_title, campus="M", code="M-LATE", location="Shelf")
        self.loan = services.checkout(self.staff, self.student.pk, late_copy.pk, confirmation_token=uuid4())
        self.first = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        self.second = services.request_hold(self.other, self.title.pk, "M", request_token=uuid4())

    def eligible(self):
        return [hold.pk for hold in services.eligible_waiting(self.title.pk, "M", self.clock.return_value)]

    def test_exact_due_time_moves_the_queue_on_and_return_restores_the_order(self):
        self.clock.return_value = self.loan.due_at - timedelta(seconds=1)
        self.assertEqual(self.eligible(), [self.first.pk, self.second.pk])
        self.clock.return_value = self.loan.due_at
        self.assertEqual(self.eligible(), [self.second.pk])

        events = CirculationEvent.objects.count()
        with self.assertRaises(services.CirculationError):
            services.mark_hold_ready(self.staff, self.first.pk, self.copy.pk)
        self.first.refresh_from_db()
        self.copy.refresh_from_db()
        self.assertEqual((self.first.status, self.copy.status, CirculationEvent.objects.count()),
                         (BookHold.Status.WAITING, BookCopy.Status.AVAILABLE, events))

        services.return_loan(self.staff, self.loan.pk)
        self.assertEqual(self.eligible(), [self.first.pk, self.second.pk])

    def test_next_member_gets_the_copy_while_the_first_is_overdue(self):
        self.clock.return_value = self.loan.due_at
        ready = services.mark_hold_ready(self.staff, self.second.pk, self.copy.pk)
        self.assertEqual(ready.status, BookHold.Status.READY)
        self.first.refresh_from_db()
        self.assertEqual((self.first.status, self.first.closed_at), (BookHold.Status.WAITING, None))

    def test_waiting_overdue_member_does_not_block_direct_checkout_or_renewal(self):
        services.cancel_hold(self.other, self.second.pk)
        self.clock.return_value = self.loan.due_at
        loan = services.checkout(self.staff, self.other.pk, self.copy.pk, confirmation_token=uuid4())
        self.assertEqual(services.renewal_block_reason(loan, self.clock.return_value), "")
        services.return_loan(self.staff, self.loan.pk)
        self.assertIn("Another member is waiting", services.renewal_block_reason(loan, self.clock.return_value))

    def test_ready_pickup_stays_until_its_deadline_and_checkout_is_denied(self):
        self.clock.return_value = self.loan.due_at - timedelta(hours=1)
        services.mark_hold_ready(self.staff, self.first.pk, self.copy.pk)
        self.clock.return_value = self.loan.due_at
        with self.assertRaisesMessage(services.CirculationError, "overdue loan"):
            services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=self.first.pk)
        self.first.refresh_from_db()
        self.assertEqual(self.first.status, BookHold.Status.READY)
        self.clock.return_value = self.first.expires_at
        self.assertEqual(services.expire_due_holds(), 1)
        services.return_loan(self.staff, self.loan.pk)
        self.assertEqual(self.eligible(), [self.second.pk])

    def test_staff_member_and_catalogue_pages_agree(self):
        self.clock.return_value = self.loan.due_at
        self.client.force_login(self.staff)
        page = self.client.get(self.url("staff-workspace"), {"tab": "holds"}).context["page"]
        rows = {hold.pk: hold for hold in page}
        self.assertFalse(rows[self.first.pk].can_mark_ready)
        self.assertEqual(rows[self.first.pk].ready_hint, "Member has an overdue loan. The next member can be served.")
        self.assertTrue(rows[self.second.pk].can_mark_ready)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.url("my-library")),
                            "On hold until you return your overdue book. You keep your place in the queue.")
        catalogue = self.client.get(self.url("catalogue"), {"q": self.title.title, "campus": "M"})
        self.assertEqual([book.waiting_count for book in catalogue.context["page"] if book.pk == self.title.pk], [1])


class LoanLimitQueueTests(CirculationTestCase):
    """A member with five loans keeps a place in the queue but cannot hold up anyone else."""

    def setUp(self):
        self.at = datetime(2027, 3, 25, 2, tzinfo=UTC)
        self.clock = patch("circulation.clock.now", return_value=self.at).start()
        self.addCleanup(patch.stopall)
        self.loans = [self.lend(number) for number in range(4)]
        self.first = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        self.second = services.request_hold(self.other, self.title.pk, "M", request_token=uuid4())

    def lend(self, number):
        title = BookTitle.objects.create(title="Lent", author="A", subject="S", catalogue_code=f"LENT-{number}")
        copy = BookCopy.objects.create(title=title, campus="S", code=f"S-LENT-{number}", location="Shelf")
        return services.checkout(self.staff, self.student.pk, copy.pk, confirmation_token=uuid4())

    def eligible(self):
        return [hold.pk for hold in services.eligible_waiting(self.title.pk, "M", self.at)]

    def test_fifth_loan_moves_the_queue_on_and_a_return_restores_the_order(self):
        self.assertEqual(self.eligible(), [self.first.pk, self.second.pk])
        self.lend(4)
        self.assertEqual(self.eligible(), [self.second.pk])
        with self.assertRaisesMessage(services.CirculationError, "earliest eligible"):
            services.mark_hold_ready(self.staff, self.first.pk, self.copy.pk)
        services.return_loan(self.staff, self.loans[0].pk)
        self.assertEqual(self.eligible(), [self.first.pk, self.second.pk])

    def test_next_member_gets_the_copy_while_the_first_is_at_the_limit(self):
        self.lend(4)
        services.mark_hold_ready(self.staff, self.second.pk, self.copy.pk)
        services.checkout(self.staff, self.other.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=self.second.pk)
        self.first.refresh_from_db()
        self.assertEqual(self.first.status, BookHold.Status.WAITING)

    def test_staff_and_member_pages_give_the_reason(self):
        self.lend(4)
        self.client.force_login(self.staff)
        page = self.client.get(self.url("staff-workspace"), {"tab": "holds"}).context["page"]
        rows = {hold.pk: hold for hold in page}
        self.assertFalse(rows[self.first.pk].can_mark_ready)
        self.assertEqual(rows[self.first.pk].ready_hint, "Member has five active loans. The next member can be served.")
        self.assertTrue(rows[self.second.pk].can_mark_ready)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.url("my-library")),
                            "On hold until you return one of your five loans. You keep your place in the queue.")

    def test_ready_pickup_tells_the_member_to_return_a_loan_first(self):
        services.mark_hold_ready(self.staff, self.first.pk, self.copy.pk)
        self.lend(4)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.url("my-library")),
                            "Return one of your five loans before the pickup deadline to collect this one.")
