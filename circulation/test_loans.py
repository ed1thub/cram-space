from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from . import services, policy
from .models import BookCopy, BookHold, BookLoan, CirculationEvent
from .test_catalogue import CirculationTestCase


class LoanTests(CirculationTestCase):
    def setUp(self):
        self.at = datetime(2027, 3, 25, 2, tzinfo=UTC)
        self.clock = patch("circulation.clock.now", return_value=self.at).start()
        self.addCleanup(patch.stopall)

    def checkout(self, copy=None, student=None, token=None, hold=None):
        return services.checkout(
            self.staff, (student or self.student).pk, (copy or self.copy).pk,
            confirmation_token=token or uuid4(), hold_id=hold.pk if hold else None,
        )

    def test_checkout_due_14_calendar_days(self):
        loan = self.checkout()
        self.assertEqual(loan.due_at, policy.loan_due_at(self.at, "M"))
        self.assertEqual(loan.due_at.astimezone(UTC) - self.at, timedelta(days=14, hours=1))

    def test_limit_five_across_campuses(self):
        self.checkout()
        self.checkout(self.sydney)
        extra = [BookCopy.objects.create(title=self.title, campus="S", code=f"S-extra-{number}", location="Shelf")
                 for number in range(3)]
        for spare in extra[:2]:
            self.checkout(spare)
        copy = BookCopy.objects.create(title=self.title, campus="M", code="M-extra", location="Shelf")
        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        services.mark_hold_ready(self.staff, hold.pk, copy.pk)
        self.checkout(extra[2])
        with self.assertRaises(services.CirculationError):
            self.checkout(copy, hold=hold)
        hold.refresh_from_db()
        self.assertEqual(hold.status, BookHold.Status.READY)
        self.assertEqual(BookLoan.objects.filter(student=self.student, returned_at__isnull=True).count(), 5)

    def test_overdue_loan_blocks_checkout(self):
        token = uuid4()
        loan = self.checkout(token=token)
        self.clock.return_value = loan.due_at
        with self.assertRaisesMessage(
            services.CirculationError,
            "This member has an overdue loan. Return it before borrowing another book.",
        ):
            self.checkout(self.sydney)
        self.assertEqual(BookLoan.objects.count(), 1)
        # A repeated confirmation still reports the original loan.
        self.assertEqual(self.checkout(token=token).pk, loan.pk)
        services.return_loan(self.staff, loan.pk)
        self.checkout(self.sydney)

    def test_overdue_loan_blocks_a_book_request(self):
        earlier, token = uuid4(), uuid4()
        first = services.request_hold(self.student, self.title.pk, "S", request_token=earlier)
        loan = self.checkout()
        self.clock.return_value = loan.due_at
        message = "You have an overdue loan. Return it before requesting another book."
        with self.assertRaisesMessage(services.CirculationError, message):
            services.request_hold(self.student, self.title.pk, "M", request_token=token)
        # A repeated request still reports the first one.
        self.assertEqual(services.request_hold(self.student, self.title.pk, "S", request_token=earlier).pk, first.pk)
        self.client.force_login(self.student)
        response = self.client.post(self.url("request-hold", self.title.pk), {"campus": "M", "request_token": token})
        self.assertContains(response, message, status_code=409)
        services.return_loan(self.staff, loan.pk)
        services.request_hold(self.student, self.title.pk, "M", request_token=token)

    def test_duplicate_checkout_token_returns_same_loan(self):
        token = uuid4()
        loan = self.checkout(token=token)
        self.assertEqual(self.checkout(token=token).pk, loan.pk)
        with self.assertRaises(services.CirculationError):
            self.checkout(self.sydney, token=token)
        services.return_loan(self.staff, loan.pk)
        self.assertEqual(self.checkout(token=token).pk, loan.pk)
        self.assertEqual(BookLoan.objects.count(), 1)
        self.assertEqual(loan.events.filter(kind=CirculationEvent.Kind.CHECKOUT).count(), 1)

    def test_renew_once_and_queue_blocks(self):
        loan = self.checkout()
        hold = services.request_hold(self.other, self.title.pk, "M", request_token=uuid4())
        with self.assertRaises(services.CirculationError):
            services.renew_loan(self.student, loan.pk)
        copy = BookCopy.objects.create(title=self.title, campus="M", code="M-extra", location="Shelf")
        services.mark_hold_ready(self.staff, hold.pk, copy.pk)
        renewed = services.renew_loan(self.student, loan.pk)
        self.assertEqual(renewed.due_at, policy.renewal_due_at(loan.due_at, "M"))
        self.assertEqual(renewed.renewal_count, 1)
        with self.assertRaises(services.CirculationError):
            services.renew_loan(self.staff, loan.pk)

    def test_overdue_copy_not_available(self):
        loan = self.checkout()
        self.clock.return_value = loan.due_at
        with self.assertRaises(services.CirculationError):
            services.renew_loan(self.student, loan.pk)
        with self.assertRaises(services.CirculationError):
            self.checkout(student=self.other)
        self.copy.refresh_from_db()
        self.assertEqual(self.copy.status, BookCopy.Status.ON_LOAN)

    def test_staff_return_preserves_audit_and_queue(self):
        hold = services.request_hold(self.student, self.title.pk, "M", request_token=uuid4())
        services.mark_hold_ready(self.staff, hold.pk, self.copy.pk)
        loan = self.checkout(hold=hold)
        hold.refresh_from_db()
        self.assertEqual(hold.status, BookHold.Status.FULFILLED)
        returned = services.return_loan(self.staff, loan.pk)
        self.assertEqual(returned.returned_at, self.at)
        self.assertEqual(loan.events.filter(kind=CirculationEvent.Kind.RETURNED).count(), 1)
        # A repeated return reports the original one and records nothing new.
        self.at += timedelta(minutes=1)
        self.assertEqual(services.return_loan(self.staff, loan.pk).returned_at, returned.returned_at)
        self.assertEqual(loan.events.filter(kind=CirculationEvent.Kind.RETURNED).count(), 1)
