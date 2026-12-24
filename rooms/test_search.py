from datetime import UTC, date, datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Booking

from .models import Room, Slot


MELBOURNE = ZoneInfo("Australia/Melbourne")


class RoomSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        student_group, _ = Group.objects.get_or_create(name="Student")
        staff_group, _ = Group.objects.get_or_create(name="Staff")
        cls.student = User.objects.create_user(username="search_student")
        cls.student.groups.add(student_group)
        cls.other_student = User.objects.create_user(
            username="private_booking_holder",
            first_name="PrivateGivenName",
            last_name="PrivateFamilyName",
        )
        cls.other_student.groups.add(student_group)
        cls.staff = User.objects.create_user(username="search_staff")
        cls.staff.groups.add(staff_group)

        cls.small_room = Room.objects.create(
            library_code="ML-01", name="Small room", location="Level 2", capacity=2,
        )
        cls.large_room = Room.objects.create(
            library_code="ML-16", name="Large room", location="Level 1", capacity=6,
        )
        cls.day_start = datetime(2027, 1, 5, tzinfo=MELBOURNE)

    def setUp(self):
        self.url = reverse("rooms:search")
        self.filters = {"date": self.day_start.date().isoformat(), "min_capacity": 4}
        self.client.force_login(self.student)

    def create_slot(self, starts_at, *, room=None, blocked=False):
        return Slot.objects.create(
            room=room or self.large_room,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(hours=1),
            is_blocked=blocked,
        )

    def test_student_can_open_search_from_dashboard(self):
        dashboard = self.client.get(reverse("student_dashboard"))
        self.assertContains(dashboard, f'href="{self.url}"')
        response = self.client.get(self.url)
        self.assertContains(response, "Choose a campus, date and party size")
        self.assertEqual(response.context["form"].initial["date"], timezone.localdate())

    def test_search_requires_a_student_account(self):
        self.client.logout()
        self.assertRedirects(
            self.client.get(self.url), f"{reverse('login')}?next={self.url}"
        )
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.staff.groups.add(self.student.groups.get())
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_capacity_and_melbourne_date_filter(self):
        first_start = self.day_start.replace(hour=9)
        first = self.create_slot(first_start)
        last = self.create_slot(self.day_start.replace(hour=17))
        self.create_slot(first_start, room=self.small_room)
        self.create_slot(first_start - timedelta(days=1))
        self.create_slot(first_start + timedelta(days=1))
        self.create_slot(self.day_start.replace(hour=8))
        self.create_slot(self.day_start.replace(hour=18))

        response = self.client.get(self.url, self.filters)

        self.assertContains(response, "Max")
        self.assertContains(response, "3–6 people")
        self.assertNotContains(response, self.large_room.library_code)
        self.assertNotContains(response, "Level 1")
        self.assertNotContains(response, self.small_room.library_code)
        self.assertEqual(list(response.context["slots"]), [first, last])

    def test_melbourne_date_filter_across_daylight_saving_start(self):
        start = datetime(2027, 10, 3, 9, tzinfo=MELBOURNE)
        first = self.create_slot(start)
        last = self.create_slot(start.replace(hour=17))
        self.create_slot(start - timedelta(days=1))
        self.create_slot(start + timedelta(days=1))

        response = self.client.get(self.url, {"date": date(2027, 10, 3), "min_capacity": 4})

        self.assertEqual(list(response.context["slots"]), [first, last])

    def test_repeated_melbourne_hour_remains_visible_in_historical_bookings(self):
        starts_at = datetime(2027, 4, 3, 15, tzinfo=UTC)
        slot = self.create_slot(starts_at)
        booking = Booking.objects.create(slot=slot, student=self.student)

        search = self.client.get(self.url, {"date": "2027-04-04", "min_capacity": 4})
        history = self.client.get(reverse("bookings:history"))
        detail = self.client.get(reverse("bookings:detail", args=[booking.pk]))

        self.assertEqual(list(search.context["slots"]), [])
        self.assertContains(detail, "2:00 AM AEDT")
        self.assertContains(detail, "2:00 AM AEST")
        self.assertContains(history, "2:00 AM AEDT")

    def test_booking_buttons_group_rooms_by_type_without_room_id(self):
        other_room = Room.objects.create(
            library_code="ML-17", name=self.large_room.name, location="Level 2", capacity=6,
        )
        starts_at = self.day_start + timedelta(hours=10)
        self.create_slot(starts_at)
        self.create_slot(starts_at, room=other_room)

        with patch("rooms.availability.now", return_value=self.day_start):
            response = self.client.get(self.url, self.filters)

        self.assertContains(response, 'aria-label="Book Max at 10:00 AM AEDT"', count=1)
        self.assertContains(response, '2</strong> <span data-pick="rooms">rooms</span> available')
        for room in (self.large_room, other_room):
            self.assertNotContains(response, room.library_code)
            self.assertNotContains(response, room.location)
        self.assertContains(response, 'name="start_hour" value="10"')

    def test_availability_and_booking_holder_privacy(self):
        now = self.day_start.replace(hour=11)
        started = self.create_slot(now)
        available = self.create_slot(now + timedelta(hours=1))
        blocked = self.create_slot(now + timedelta(hours=2), blocked=True)
        reserved = self.create_slot(now + timedelta(hours=3))
        checked_in = self.create_slot(now - timedelta(hours=1))
        cancelled = self.create_slot(now + timedelta(hours=4))
        released = self.create_slot(now - timedelta(hours=2))
        for slot, status in [
            (reserved, Booking.Status.RESERVED),
            (checked_in, Booking.Status.CHECKED_IN),
            (cancelled, Booking.Status.CANCELLED),
            (released, Booking.Status.RELEASED),
        ]:
            Booking.objects.create(slot=slot, student=self.other_student, status=status)

        with patch("rooms.availability.now", return_value=now):
            response = self.client.get(self.url, self.filters)

        self.assertEqual(response.status_code, 200)
        statuses = {slot.pk: slot.availability for slot in response.context["slots"]}
        self.assertEqual(statuses, {
            started.pk: "Unavailable",
            available.pk: "Available",
            blocked.pk: "Blocked",
            reserved.pk: "Taken",
            checked_in.pk: "Taken",
            cancelled.pk: "Available",
            released.pk: "Unavailable",
        })
        self.assertEqual(sum(window["count"] for window in response.context["windows"]), 2)
        self.assertNotContains(response, self.large_room.library_code)
        for identity in ("private_booking_holder", "PrivateGivenName", "PrivateFamilyName"):
            self.assertNotContains(response, identity)

    def test_invalid_filter_shows_field_errors(self):
        response = self.client.get(self.url, {"date": "bad-date", "min_capacity": 0})

        self.assertContains(response, "Enter a valid date.")
        self.assertContains(response, "Ensure this value is greater than or equal to 1.")
        self.assertIsNone(response.context["slots"])
        self.assertNotContains(response, "No matching rooms")

    def test_valid_search_without_matches_shows_empty_state(self):
        response = self.client.get(self.url, self.filters)

        self.assertContains(response, "No available rooms for this search")

    def test_optional_start_hour_filters_exact_local_hour(self):
        self.create_slot(self.day_start.replace(hour=10))
        self.create_slot(self.day_start.replace(hour=11))
        with patch("rooms.availability.now", return_value=self.day_start):
            response = self.client.get(self.url, {**self.filters, "start_hour": "11"})
        self.assertEqual([window["starts_at"].hour for window in response.context["windows"]], [11])
        self.assertContains(response, 'name="start_hour" value="11"')
        for bad_hour in (8, 18, "10:30"):
            self.assertIn("start_hour", self.client.get(self.url, {**self.filters, "start_hour": bad_hour}).context["form"].errors)

    def test_search_is_read_only(self):
        slot = self.create_slot(self.day_start.replace(hour=9))
        booking = Booking.objects.create(slot=slot, student=self.student)

        self.assertEqual(self.client.get(self.url, self.filters).status_code, 200)
        self.assertEqual(self.client.post(self.url, self.filters).status_code, 405)
        self.assertEqual(Slot.objects.count(), 1)
        self.assertEqual(Booking.objects.count(), 1)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.RESERVED)

    def test_times_are_grouped_by_room_type_with_full_times_disabled(self):
        full = self.create_slot(self.day_start.replace(hour=10))
        self.create_slot(self.day_start.replace(hour=11))
        Booking.objects.create(slot=full, student=self.other_student)

        response = self.client.get(self.url, self.filters)

        self.assertEqual([offer["room_type"] for offer in response.context["room_offers"]], ["max"])
        self.assertContains(response, 'disabled aria-label="10:00 AM AEDT, not available"', count=1)
        self.assertNotContains(response, 'aria-label="Book Max at 10:00 AM AEDT"')
        self.assertContains(response, 'aria-label="Book Max at 11:00 AM AEDT"', count=1)
        self.assertEqual(response.context["selected"]["row"]["starts_at"].hour, 11)

    def test_home_shows_only_the_students_own_next_booking(self):
        later = self.create_slot(self.day_start.replace(hour=11))
        sooner = self.create_slot(self.day_start.replace(hour=9))
        other = self.create_slot(self.day_start.replace(hour=9), room=self.small_room)
        Booking.objects.create(slot=later, student=self.student)
        booking = Booking.objects.create(slot=sooner, student=self.student)
        Booking.objects.create(slot=other, student=self.other_student)

        response = self.client.get(reverse("student_dashboard"))

        self.assertContains(response, "Your next room")
        self.assertContains(response, f'href="{reverse("bookings:detail", args=[booking.pk])}"', count=1)
        self.assertNotContains(response, "ML-01")
