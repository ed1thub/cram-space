from datetime import datetime, time, timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.db.models import DateTimeField, Value
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from rooms.models import Room, Slot

from .models import Booking


class ReservationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        student_role = Group.objects.create(name="Student")
        staff_role = Group.objects.create(name="Staff")
        cls.student = User.objects.create_user(username="reserving_student")
        cls.student.groups.add(student_role)
        cls.other = User.objects.create_user(username="other_student")
        cls.other.groups.add(student_role)
        cls.staff = User.objects.create_user(username="reservation_staff")
        cls.staff.groups.add(staff_role)
        cls.mixed = User.objects.create_user(username="reservation_mixed")
        cls.mixed.groups.add(student_role, staff_role)
        cls.room = Room.objects.create(name="Seminar room", location="Level 2", capacity=6, library_code="ML-16")
        cls.start = timezone.make_aware(datetime.combine(timezone.localdate() + timedelta(days=1), time(10)))
        cls.slot = cls.create_slot(cls.start)

    @classmethod
    def create_slot(cls, start, *, blocked=False):
        return Slot.objects.create(
            room=cls.room, starts_at=start, ends_at=start + timedelta(hours=1), is_blocked=blocked,
        )

    def setUp(self):
        self.client.force_login(self.student)
        self.search = reverse("rooms:search")
        self.filters = {"date": timezone.localdate(self.slot.starts_at).isoformat(), "campus": "M", "party_size": 6}
        self.reserve = reverse("bookings:confirm-type")

    def request_data(self, slot=None, **extra):
        starts_at = timezone.localtime((slot or self.slot).starts_at)
        return {
            "campus": "M", "date": starts_at.date().isoformat(), "start_hour": starts_at.hour,
            "party_size": 6, "room_type": "max", "action": "reserve", "confirmation_token": uuid4(), **extra,
        }

    def test_student_books_from_search_and_sees_owned_reserved_booking(self):
        results = self.client.get(self.search, self.filters)
        self.assertContains(results, f'action="{reverse("bookings:confirm-type")}"')
        self.assertNotContains(results, self.room.library_code)

        response = self.client.post(self.reserve, self.request_data(student_id=self.other.pk))
        booking = Booking.objects.get()
        self.assertEqual(
            (booking.student_id, booking.slot_id, booking.status),
            (self.student.pk, self.slot.pk, Booking.Status.RESERVED),
        )
        detail = reverse("bookings:detail", args=[booking.pk])
        self.assertRedirects(response, detail)
        self.assertContains(self.client.get(detail), "Reserved")
        self.assertContains(self.client.get(reverse("bookings:history")), f'href="{detail}"')

    def test_unavailable_reservation_returns_to_the_original_search_filters(self):
        results = self.client.get(self.search, self.filters)
        Booking.objects.create(slot=self.slot, student=self.other)
        response = self.client.post(self.reserve, self.request_data())

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.context["search_url"], reverse("rooms:search", query={**self.filters, "start_hour": 10}))
        self.assertContains(results, 'type="hidden" name="party_size" value="6"')
        self.assertEqual(Booking.objects.filter(slot=self.slot, student=self.student).count(), 0)

    def test_cancelled_booking_stays_in_history_and_another_student_can_reserve(self):
        self.assertEqual(self.client.post(self.reserve, self.request_data()).status_code, 302)
        original = Booking.objects.get()
        cancel = reverse("bookings:cancel", args=[original.pk])
        detail = reverse("bookings:detail", args=[original.pk])
        other = Client()
        other.force_login(self.other)
        self.assertEqual(other.post(cancel).status_code, 404)
        self.assertEqual(other.get(detail).status_code, 404)
        self.assertNotContains(other.get(self.search, self.filters), f'action="{reverse("bookings:confirm-type")}"')
        api = reverse("availability-api")
        self.assertEqual(other.get(api, self.filters).json()["slots"][0]["eligible_actions"], [])

        self.assertRedirects(self.client.post(cancel), detail)
        original.refresh_from_db()
        self.assertEqual(original.status, Booking.Status.CANCELLED)
        self.assertIsNotNone(original.cancelled_at)
        self.assertContains(self.client.get(reverse("bookings:history")), "Cancelled")
        self.assertContains(other.get(self.search, self.filters), f'action="{reverse("bookings:confirm-type")}"')
        self.assertEqual(other.get(api, self.filters).json()["slots"][0]["eligible_actions"], ["reserve"])

        self.assertEqual(other.post(self.reserve, self.request_data()).status_code, 302)
        self.assertEqual(Booking.objects.get(status=Booking.Status.RESERVED).student, self.other)
        self.assertEqual(Booking.objects.count(), 2)

    def test_only_eligible_slots_offer_booking_and_reject_direct_requests(self):
        extra_slots = [
            self.create_slot(self.start - timedelta(days=2)),
            self.create_slot(self.start + timedelta(hours=1), blocked=True),
            self.create_slot(self.start + timedelta(hours=2)),
            self.create_slot(self.start + timedelta(hours=3)),
        ]
        for slot, status in zip(extra_slots[2:], (Booking.Status.RESERVED, Booking.Status.CHECKED_IN)):
            Booking.objects.create(slot=slot, student=self.other, status=status)

        for slot in extra_slots:
            with self.subTest(slot=slot.pk):
                data = self.request_data(slot)
                results = self.client.get(self.search, {
                    **self.filters, "date": data["date"], "start_hour": data["start_hour"],
                })
                self.assertNotContains(results, f'action="{self.reserve}"')
                response = self.client.post(self.reserve, data)
                self.assertContains(response, "This slot is no longer available", status_code=409)
                self.assertNotContains(response, self.other.username, status_code=409)
        self.assertEqual(Booking.objects.count(), 2)

    def test_reservation_and_cancellation_close_at_slot_start(self):
        with patch("rooms.availability.now", return_value=self.slot.starts_at):
            self.assertEqual(self.client.post(self.reserve, self.request_data()).status_code, 409)
        self.assertFalse(Booking.objects.exists())

        self.assertEqual(self.client.post(self.reserve, self.request_data()).status_code, 302)
        booking = Booking.objects.get()
        cancel = reverse("bookings:cancel", args=[booking.pk])
        time_at_start = Value(self.slot.starts_at, output_field=DateTimeField())
        with patch("bookings.views.Now", return_value=time_at_start):
            self.assertEqual(self.client.post(cancel).status_code, 409)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.RESERVED)
        self.assertIsNone(booking.cancelled_at)

    def test_reservation_rolls_back_if_the_slot_starts_after_the_eligibility_check(self):
        with patch("django.db.models.fields.timezone.now", return_value=self.slot.starts_at):
            self.assertEqual(self.client.post(self.reserve, self.request_data()).status_code, 409)
        self.assertFalse(Booking.objects.exists())

    def test_staff_block_and_reopen_control_actual_student_reservation(self):
        staff = Client()
        staff.force_login(self.staff)
        status_url = reverse("rooms:staff-slot-status", args=[self.slot.pk])
        self.assertEqual(staff.post(status_url, {"action": "block"}).status_code, 302)
        self.assertEqual(self.client.post(self.reserve, self.request_data()).status_code, 409)
        self.assertFalse(Booking.objects.exists())
        self.assertEqual(staff.post(status_url, {"action": "reopen"}).status_code, 302)
        self.assertEqual(self.client.post(self.reserve, self.request_data()).status_code, 302)
        blocked = staff.post(status_url, {"action": "block"}, follow=True)
        self.assertContains(blocked, "Only future slots without an active booking")
        self.slot.refresh_from_db()
        self.assertFalse(self.slot.is_blocked)
        self.assertEqual(Booking.objects.get().status, Booking.Status.RESERVED)

    def test_reservation_requires_student_and_a_csrf_protected_post(self):
        self.client.logout()
        self.assertRedirects(self.client.post(self.reserve, self.request_data()), f"{reverse('login')}?next={self.reserve}")
        for user in (self.staff, self.mixed):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertEqual(self.client.post(self.reserve, self.request_data()).status_code, 403)
        student = Client(enforce_csrf_checks=True)
        student.force_login(self.student)
        self.assertEqual(student.get(self.reserve, self.request_data()).status_code, 200)
        self.assertFalse(Booking.objects.exists())
        self.assertEqual(student.post(self.reserve, self.request_data()).status_code, 403)
        self.assertFalse(Booking.objects.exists())

        student.get(self.search, self.filters)
        token = student.cookies["csrftoken"].value
        self.assertEqual(student.post(self.reserve, self.request_data(csrfmiddlewaretoken=token)).status_code, 302)
        self.assertEqual(student.post(self.reserve, self.request_data(csrfmiddlewaretoken=token)).status_code, 409)
        self.assertEqual(Booking.objects.count(), 1)
