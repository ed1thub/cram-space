from datetime import timedelta

from django.contrib.auth.models import User, Group
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from rooms.models import Room, Slot
from .models import Booking, ReleaseEvent


class BookingModelTests(TestCase):

    def setUp(self):
        student_group = Group.objects.create(name="Student")

        self.student_one = User.objects.create_user(
            username="student_one"
        )

        self.student_two = User.objects.create_user(
            username="student_two"
        )

        self.student_one.groups.add(student_group)
        self.student_two.groups.add(student_group)

        self.room = Room.objects.create(
            name="Study Room A",
            location="Building A",
            capacity=6,
        )

        start = timezone.now().replace(minute=0, second=0, microsecond=0) + timedelta(days=1)

        self.slot = Slot.objects.create(
            room=self.room,
            starts_at=start,
            ends_at=start + timedelta(minutes=60),
        )

    def test_create_valid_booking(self):
        booking = Booking.objects.create(
            slot=self.slot,
            student=self.student_one,
        )

        self.assertEqual(
            booking.status,
            Booking.Status.RESERVED,
        )

        self.assertEqual(booking.student, self.student_one)
        self.assertEqual(booking.slot, self.slot)
        self.assertIsNotNone(booking.created_at)

    def test_double_booking_rejected(self):
        Booking.objects.create(
            slot=self.slot,
            student=self.student_one,
            status=Booking.Status.RESERVED,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Booking.objects.create(
                    slot=self.slot,
                    student=self.student_two,
                    status=Booking.Status.RESERVED,
                )

    def test_checked_in_slot_cannot_be_booked(self):
        Booking.objects.create(
            slot=self.slot,
            student=self.student_one,
            status=Booking.Status.CHECKED_IN,
            checked_in_at=self.slot.starts_at,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Booking.objects.create(
                    slot=self.slot,
                    student=self.student_two,
                )

    def test_booking_after_cancellation_allowed(self):
        original = Booking.objects.create(
            slot=self.slot,
            student=self.student_one,
            status=Booking.Status.CANCELLED,
            cancelled_at=timezone.now(),
        )

        new_booking = Booking.objects.create(
            slot=self.slot,
            student=self.student_two,
        )

        original.refresh_from_db()

        self.assertEqual(
            original.status,
            Booking.Status.CANCELLED,
        )

        self.assertEqual(
            new_booking.status,
            Booking.Status.RESERVED,
        )

        self.assertEqual(self.slot.bookings.count(), 2)

    def test_booking_after_release_allowed(self):
        original = Booking.objects.create(
            slot=self.slot,
            student=self.student_one,
            status=Booking.Status.RELEASED,
        )

        new_booking = Booking.objects.create(
            slot=self.slot,
            student=self.student_two,
            status=Booking.Status.CHECKED_IN,
            checked_in_at=(
                self.slot.starts_at + timedelta(minutes=20)
            ),
        )

        original.refresh_from_db()

        self.assertEqual(
            original.status,
            Booking.Status.RELEASED,
        )

        self.assertEqual(
            new_booking.status,
            Booking.Status.CHECKED_IN,
        )

        self.assertEqual(self.slot.bookings.count(), 2)
        self.assertNotEqual(original.pk, new_booking.pk)

    def test_invalid_booking_status_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Booking.objects.create(
                    slot=self.slot,
                    student=self.student_one,
                    status="invalid_status",
                )

class ReleaseEventModelTests(TestCase):

    def setUp(self):
        student_group = Group.objects.create(name="Student")
        staff_group = Group.objects.create(name="Staff")

        self.student = User.objects.create_user(
            username="student_one"
        )

        self.staff = User.objects.create_user(
            username="staff_one"
        )

        self.student.groups.add(student_group)
        self.staff.groups.add(staff_group)

        self.room = Room.objects.create(
            name="Study Room A",
            location="Building A",
            capacity=6,
        )

        start = timezone.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)

        self.slot = Slot.objects.create(
            room=self.room,
            starts_at=start,
            ends_at=start + timedelta(minutes=60),
        )

        self.booking = Booking.objects.create(
            slot=self.slot,
            student=self.student,
            status=Booking.Status.RELEASED,
        )

    def test_create_release_event(self):
        event = ReleaseEvent.objects.create(
            booking=self.booking,
            released_by=self.staff,
            reason="Student did not check in.",
        )

        self.assertEqual(event.booking, self.booking)
        self.assertEqual(event.released_by, self.staff)
        self.assertIsNotNone(event.released_at)

        self.assertEqual(
            event.reason,
            "Student did not check in.",
        )

    def test_duplicate_release_event_rejected(self):
        ReleaseEvent.objects.create(
            booking=self.booking,
            released_by=self.staff,
            reason="Confirmed no-show.",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ReleaseEvent.objects.create(
                    booking=self.booking,
                    released_by=self.staff,
                    reason="Duplicate release.",
                )

    def test_release_history_preserved_after_rebooking(self):
        event = ReleaseEvent.objects.create(
            booking=self.booking,
            released_by=self.staff,
            reason="Confirmed no-show.",
        )

        new_student = User.objects.create_user(
            username="student_two"
        )

        new_student.groups.add(
            Group.objects.get(name="Student")
        )

        new_booking = Booking.objects.create(
            slot=self.slot,
            student=new_student,
            status=Booking.Status.CHECKED_IN,
            checked_in_at=timezone.now(),
        )

        self.booking.refresh_from_db()
        event.refresh_from_db()

        self.assertEqual(
            self.booking.status,
            Booking.Status.RELEASED,
        )

        self.assertEqual(event.booking, self.booking)

        self.assertEqual(
            new_booking.status,
            Booking.Status.CHECKED_IN,
        )

        self.assertEqual(new_booking.slot, self.slot)
        self.assertNotEqual(new_booking.pk, self.booking.pk)
        self.assertEqual(self.slot.bookings.count(), 2)

        self.assertEqual(
            ReleaseEvent.objects.count(),
            1,
        )
