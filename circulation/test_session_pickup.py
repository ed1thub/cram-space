from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from django.db import IntegrityError
from django.db.models import DateTimeField, Value
from django.db.models.functions import Now
from django.urls import reverse

from bookings.models import Booking, ReleaseEvent
from rooms.models import Room, Slot

from . import services
from .models import BookCopy, BookHold, BookLoan, BookTitle, CirculationEvent
from .test_catalogue import CirculationTestCase


class SessionPickupTests(CirculationTestCase):
    def setUp(self):
        self.start = datetime(2027, 1, 5, 0, tzinfo=UTC)
        self.at = self.start - timedelta(minutes=5)
        for target in ("circulation.clock.now", "bookings.views.now", "django.utils.timezone.now"):
            mock = patch(target, side_effect=lambda: self.at)
            mock.start()
            self.addCleanup(mock.stop)

        def sqlite_now(_expression, compiler, connection, **extra):
            return compiler.compile(Value(self.at, output_field=DateTimeField()))

        clock_patch = patch.object(Now, "as_sqlite", sqlite_now)
        clock_patch.start()
        self.addCleanup(clock_patch.stop)
        self.booking = self.room_booking(self.student, "ML-01")
        self.other_booking = self.room_booking(self.other, "ML-02")

    def room_booking(self, student, code):
        room = Room.objects.create(name=code, location="Library", capacity=2, library_code=code)
        slot = Slot.objects.create(room=room, starts_at=self.start, ends_at=self.start + timedelta(hours=1))
        return Booking.objects.create(slot=slot, student=student, party_size=1)

    def link(self, *, student=None, booking=None, title=None, campus="M", token=None):
        return services.request_hold(
            student or self.student, (title or self.title).pk, campus,
            request_token=token or uuid4(), booking_id=(booking or self.booking).pk,
        )

    def extra_title(self, code):
        title = BookTitle.objects.create(catalogue_code=code, title=code, author="Author", subject="Study")
        copy = BookCopy.objects.create(title=title, code=f"M-{code}", campus="M", location="Shelf")
        return title, copy

    def release(self, booking=None, data=None):
        self.client.force_login(self.staff)
        return self.client.post(reverse("bookings:staff-release", args=[(booking or self.booking).pk]),
                                data or {"vacancy_confirmed": "on", "reason": "Vacancy confirmed"})

    def cancel(self, booking=None, user=None):
        self.client.force_login(user or self.student)
        return self.client.post(reverse("bookings:cancel", args=[(booking or self.booking).pk]))

    def test_link_same_student_campus_and_24h_boundary(self):
        self.at = self.start - timedelta(hours=24, seconds=1)
        with self.assertRaises(services.CirculationError):
            self.link()
        self.at += timedelta(seconds=1)
        with self.assertRaises(Booking.DoesNotExist):
            self.link(booking=self.other_booking)
        with self.assertRaises(services.CirculationError):
            self.link(campus="S")
        hold = self.link()
        self.assertEqual(hold.expires_at, self.booking.slot.ends_at)
        self.assertEqual(hold.booking_id, self.booking.pk)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url("linked-pickup", self.booking.pk)).status_code, 404)

    def test_after_cutoff_reserved_link_fails_and_skips_waiting(self):
        waiting = self.link()
        ordinary = services.request_hold(self.other, self.title.pk, "M", request_token=uuid4())
        self.client.force_login(self.student)
        response = self.client.get(self.url("catalogue"), {"campus": "M"})
        self.assertEqual(response.context["page"].object_list[0].waiting_count, 2)
        self.at = self.start + timedelta(minutes=15)
        response = self.client.get(self.url("catalogue"), {"campus": "M"})
        self.assertEqual(response.context["page"].object_list[0].waiting_count, 1)
        waiting.refresh_from_db()
        self.assertEqual(waiting.status, BookHold.Status.WAITING)
        title, _ = self.extra_title("CUTOFF")
        with self.assertRaises(services.CirculationError):
            self.link(title=title)
        with self.assertRaises(services.CirculationError):
            services.mark_hold_ready(self.staff, waiting.pk, self.copy.pk)
        self.assertEqual(services.mark_hold_ready(self.staff, ordinary.pk, self.copy.pk).status, BookHold.Status.READY)

    def test_link_expiry_at_slot_end(self):
        ready = services.mark_hold_ready(self.staff, self.link().pk, self.copy.pk)
        title, _ = self.extra_title("WAITING")
        waiting = self.link(title=title)
        self.assertEqual(ready.expires_at, self.booking.slot.ends_at)
        self.at = self.booking.slot.ends_at
        self.assertEqual(services.expire_due_holds(), 2)
        self.assertEqual(services.expire_due_holds(), 0)
        ready.refresh_from_db()
        waiting.refresh_from_db()
        self.assertEqual((ready.status, waiting.status), (BookHold.Status.EXPIRED, BookHold.Status.EXPIRED))

    def test_room_cancel_closes_only_own_session_hold(self):
        linked = services.mark_hold_ready(self.staff, self.link().pk, self.copy.pk)
        other = self.link(student=self.other, booking=self.other_booking)
        title, _ = self.extra_title("ORDINARY")
        ordinary = services.request_hold(self.student, title.pk, "M", request_token=uuid4())
        self.assertEqual(self.cancel(user=self.other).status_code, 404)
        linked.refresh_from_db()
        self.assertEqual(linked.status, BookHold.Status.READY)
        self.assertEqual(self.cancel().status_code, 302)
        linked.refresh_from_db()
        other.refresh_from_db()
        ordinary.refresh_from_db()
        self.copy.refresh_from_db()
        self.assertEqual((linked.status, other.status, ordinary.status, self.copy.status),
                         (BookHold.Status.CANCELLED, BookHold.Status.WAITING, BookHold.Status.WAITING, BookCopy.Status.AVAILABLE))
        self.assertEqual(linked.events.get(kind=CirculationEvent.Kind.ROOM_CLOSED).at,
                         Booking.objects.get(pk=self.booking.pk).cancelled_at)

    def test_valid_staff_no_show_closes_linked_waiting_and_ready(self):
        ready = services.mark_hold_ready(self.staff, self.link().pk, self.copy.pk)
        title, _ = self.extra_title("WAITING")
        waiting = self.link(title=title)
        self.assertEqual(self.release().status_code, 409)
        self.at = self.start + timedelta(minutes=15)
        self.assertEqual(self.release(data={"reason": "No checkbox"}).status_code, 400)
        ready.refresh_from_db()
        self.assertEqual(ready.status, BookHold.Status.READY)
        self.assertEqual(self.release().status_code, 302)
        ready.refresh_from_db()
        waiting.refresh_from_db()
        self.assertEqual((ready.status, waiting.status), (BookHold.Status.CANCELLED, BookHold.Status.CANCELLED))
        event = ReleaseEvent.objects.get(booking=self.booking)
        self.assertEqual(ready.events.get(kind=CirculationEvent.Kind.ROOM_CLOSED).at, event.released_at)
        self.assertEqual(ReleaseEvent.objects.filter(booking=self.booking).count(), 1)

    def test_checked_out_loan_and_general_hold_survive_release(self):
        linked = services.mark_hold_ready(self.staff, self.link().pk, self.copy.pk)
        loan = services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=linked.pk)
        title, copy = self.extra_title("INDEPENDENT")
        independent = services.request_hold(self.student, title.pk, "M", request_token=uuid4())
        services.mark_hold_ready(self.staff, independent.pk, copy.pk)
        self.at = self.start + timedelta(minutes=15)
        self.assertEqual(self.release().status_code, 302)
        linked.refresh_from_db()
        independent.refresh_from_db()
        self.copy.refresh_from_db()
        current = BookLoan.objects.get(pk=loan.pk)
        self.assertEqual((linked.status, independent.status, self.copy.status),
                         (BookHold.Status.FULFILLED, BookHold.Status.READY, BookCopy.Status.ON_LOAN))
        self.assertEqual(current.due_at, loan.due_at)
        self.assertIsNone(current.returned_at)

    def test_room_release_rollback_if_link_audit_fails(self):
        linked = services.mark_hold_ready(self.staff, self.link().pk, self.copy.pk)
        self.at = self.start + timedelta(minutes=15)
        with patch("circulation.models.CirculationEvent.objects.create", side_effect=IntegrityError("audit failed")):
            self.assertEqual(self.release().status_code, 409)
        self.booking.refresh_from_db()
        linked.refresh_from_db()
        self.copy.refresh_from_db()
        self.assertEqual((self.booking.status, linked.status, self.copy.status),
                         (Booking.Status.RESERVED, BookHold.Status.READY, BookCopy.Status.HELD))
        self.assertFalse(ReleaseEvent.objects.filter(booking=self.booking).exists())

    def test_room_cancel_rollback_if_link_audit_fails(self):
        linked = services.mark_hold_ready(self.staff, self.link().pk, self.copy.pk)
        with patch("circulation.models.CirculationEvent.objects.create", side_effect=IntegrityError("audit failed")):
            self.assertEqual(self.cancel().status_code, 409)
        self.booking.refresh_from_db()
        linked.refresh_from_db()
        self.copy.refresh_from_db()
        self.assertEqual((self.booking.status, linked.status, self.copy.status),
                         (Booking.Status.RESERVED, BookHold.Status.READY, BookCopy.Status.HELD))
        self.assertIsNone(self.booking.cancelled_at)

    def test_ready_checkout_before_release_after_cutoff(self):
        hold = services.mark_hold_ready(self.staff, self.link().pk, self.copy.pk)
        self.at = self.start + timedelta(minutes=16)
        loan = services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=hold.pk)
        self.assertEqual(self.release().status_code, 302)
        self.assertIsNone(BookLoan.objects.get(pk=loan.pk).returned_at)

    def test_release_then_checkout_denied(self):
        hold = services.mark_hold_ready(self.staff, self.link().pk, self.copy.pk)
        self.at = self.start + timedelta(minutes=15)
        self.assertEqual(self.release().status_code, 302)
        with self.assertRaises(services.CirculationError):
            services.checkout(self.staff, self.student.pk, self.copy.pk, confirmation_token=uuid4(), hold_id=hold.pk)
        self.assertFalse(BookLoan.objects.exists())

    def test_older_ordinary_hold_wins_and_link_replay_cannot_convert(self):
        ordinary = services.request_hold(self.other, self.title.pk, "M", request_token=uuid4())
        token = uuid4()
        linked = self.link(token=token)
        with self.assertRaises(services.CirculationError):
            services.mark_hold_ready(self.staff, linked.pk, self.copy.pk)
        with self.assertRaises(services.CirculationError):
            services.request_hold(self.student, self.title.pk, "M", request_token=token)
        self.assertEqual(services.mark_hold_ready(self.staff, ordinary.pk, self.copy.pk).status, BookHold.Status.READY)
        self.assertEqual(self.link(token=token).pk, linked.pk)

    def test_cutoff_skipped_for_renewal(self):
        loan = services.checkout(self.staff, self.other.pk, self.copy.pk, confirmation_token=uuid4())
        self.link()
        with self.assertRaises(services.CirculationError):
            services.renew_loan(self.other, loan.pk)
        self.at = self.start + timedelta(minutes=15)
        self.assertEqual(services.renew_loan(self.other, loan.pk).renewal_count, 1)

    def test_link_form_explicit_consent(self):
        self.client.force_login(self.student)
        url = self.url("linked-pickup", self.booking.pk)
        self.assertContains(self.client.get(url), "Link a book pickup")
        values = {"title": self.title.pk, "request_token": uuid4()}
        self.assertEqual(self.client.post(url, values).status_code, 400)
        self.assertEqual(self.client.post(url, {**values, "consent": "on"}).status_code, 302)
        self.assertTrue(BookHold.objects.filter(student=self.student, booking=self.booking).exists())



    def test_measured_linked_and_independent_recovery(self):
        linked = services.mark_hold_ready(self.staff, self.link().pk, self.copy.pk)
        title, ordinary_copy = self.extra_title("COMPARISON")
        ordinary = services.request_hold(self.student, title.pk, "M", request_token=uuid4())
        ordinary = services.mark_hold_ready(self.staff, ordinary.pk, ordinary_copy.pk)
        self.assertEqual(linked.ready_at, ordinary.ready_at)
        self.at = self.start + timedelta(minutes=15)
        self.assertEqual(self.release().status_code, 302)
        self.copy.refresh_from_db()
        ordinary_copy.refresh_from_db()
        linked.refresh_from_db()
        ordinary.refresh_from_db()
        self.assertEqual(self.copy.status, BookCopy.Status.AVAILABLE)
        self.assertEqual(ordinary_copy.status, BookCopy.Status.HELD)
        self.assertEqual(linked.closed_at - linked.ready_at, timedelta(minutes=20))
        self.at = ordinary.expires_at - timedelta(seconds=1)
        self.assertEqual(services.expire_due_holds(), 0)
        self.at = ordinary.expires_at
        self.assertEqual(services.expire_due_holds(), 1)
        ordinary.refresh_from_db()
        ordinary_copy.refresh_from_db()
        self.assertEqual(ordinary.closed_at - ordinary.ready_at, timedelta(hours=48))
        self.assertEqual(ordinary_copy.status, BookCopy.Status.AVAILABLE)
        self.assertEqual(ordinary.events.filter(kind=CirculationEvent.Kind.EXPIRED).count(), 1)
        self.assertEqual(linked.events.filter(kind=CirculationEvent.Kind.ROOM_CLOSED).count(), 1)
