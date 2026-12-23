from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, User
from django.db.models import DateTimeField, Value
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from rooms.models import Room, Slot

from .models import Booking


class CheckInTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        student = Group.objects.create(name="Student")
        staff = Group.objects.create(name="Staff")
        cls.owner = User.objects.create_user(username="check_in_owner")
        cls.other = User.objects.create_user(username="other_check_in_student")
        cls.staff = User.objects.create_user(username="check_in_staff")
        cls.owner.groups.add(student)
        cls.other.groups.add(student)
        cls.staff.groups.add(staff)
        cls.room = Room.objects.create(name="Study room", location="Library", capacity=4, library_code="ML-08")
        cls.start = datetime(2027, 1, 5, 10, tzinfo=ZoneInfo("Australia/Melbourne"))
        cls.booking = cls.create_booking(cls.start)

    @classmethod
    def create_booking(cls, start):
        slot = Slot.objects.create(room=cls.room, starts_at=start, ends_at=start + timedelta(hours=1))
        return Booking.objects.create(slot=slot, student=cls.owner)

    def setUp(self):
        self.client.force_login(self.owner)
        self.detail = reverse("bookings:detail", args=[self.booking.pk])
        self.check_in = f"/bookings/{self.booking.pk}/check-in/"

    def post_at(self, url, instant, *, client=None, data=None):
        clock = Value(instant, output_field=DateTimeField())
        with patch("bookings.views.Now", return_value=clock), patch(
            "bookings.views.now", return_value=instant,
        ):
            return (client or self.client).post(url, data or {})

    def test_owner_can_check_in_at_start_and_just_before_cutoff(self):
        later = self.create_booking(self.start + timedelta(hours=1))
        for booking, instant in (
            (self.booking, self.start),
            (later, self.start + timedelta(hours=1, minutes=14, seconds=59, milliseconds=999)),
        ):
            with self.subTest(instant=instant):
                detail = reverse("bookings:detail", args=[booking.pk])
                response = self.post_at(f"/bookings/{booking.pk}/check-in/", instant)
                self.assertRedirects(response, detail)
                booking.refresh_from_db()
                self.assertEqual(booking.status, Booking.Status.CHECKED_IN)
                self.assertEqual(booking.checked_in_at, instant)
                self.assertTrue(timezone.is_aware(booking.checked_in_at))
                with patch("bookings.views.now", return_value=instant):
                    self.assertContains(self.client.get(detail), "Checked In")
                    self.assertContains(self.client.get(reverse("bookings:history")), "Checked In")

    def test_window_rejects_early_and_late_posts(self):
        for elapsed in (timedelta(milliseconds=-1), timedelta(minutes=15), timedelta(hours=1)):
            with self.subTest(elapsed=elapsed):
                response = self.post_at(self.check_in, self.start + elapsed)
                self.assertContains(response, 'role="alert"', status_code=409)
                self.booking.refresh_from_db()
                self.assertEqual(self.booking.status, Booking.Status.RESERVED)
                self.assertIsNone(self.booking.checked_in_at)

    def test_detail_shows_check_in_only_during_window(self):
        for elapsed, eligible, message in (
            (timedelta(seconds=-1), False, "Check-in opens at"),
            (timedelta(0), True, "Check-in is open."),
            (timedelta(minutes=15), False, "Check-in closed at"),
        ):
            with self.subTest(elapsed=elapsed), patch("bookings.views.now", return_value=self.start + elapsed):
                response = self.client.get(self.detail)
                self.assertContains(response, "10:15 AM")
                self.assertContains(response, message)
                assertion = self.assertContains if eligible else self.assertNotContains
                assertion(response, f'action="{self.check_in}"')

    def test_reserved_pages_schedule_the_next_check_in_state_refresh(self):
        for instant, expected in ((self.start - timedelta(seconds=1), self.start),
                                  (self.start, self.start + timedelta(minutes=15))):
            with self.subTest(instant=instant), patch("bookings.views.now", return_value=instant):
                for url in (self.detail, reverse("bookings:history")):
                    response = self.client.get(url)
                    self.assertContains(response, f'data-booking-refresh-at="{expected.isoformat()}"')
                    self.assertContains(response, f'data-booking-refresh-url="{url}"')

    def test_detail_and_history_show_the_same_time_derived_status(self):
        for status, instant, presentation, label in (
            (Booking.Status.RESERVED, self.start, "reserved", "Reserved"),
            (Booking.Status.RESERVED, self.start + timedelta(minutes=15), "overdue", "Overdue"),
            (Booking.Status.RESERVED, self.start + timedelta(hours=1), "missed", "Missed check-in"),
            (Booking.Status.CHECKED_IN, self.start + timedelta(minutes=15), "checked_in", "Checked In"),
            (Booking.Status.CHECKED_IN, self.start + timedelta(hours=1), "completed", "Completed"),
        ):
            with self.subTest(status=status, instant=instant), patch("bookings.views.now", return_value=instant):
                Booking.objects.filter(pk=self.booking.pk).update(status=status)
                self.assertContains(self.client.get(self.detail), f'data-status="{presentation}">{label}</span>')
                self.assertContains(self.client.get(reverse("bookings:history")), f'data-status="{presentation}">{label}</span>')
                self.booking.refresh_from_db()
                self.assertEqual(self.booking.status, status)

    def test_repeat_preserves_first_timestamp_and_hides_actions(self):
        first = self.start + timedelta(minutes=1)
        self.assertEqual(self.post_at(self.check_in, first).status_code, 302)
        repeat = self.post_at(self.check_in, first + timedelta(minutes=1))
        self.assertRedirects(repeat, self.detail)
        page = self.client.get(self.detail)
        self.assertContains(page, "Checked In")
        self.assertNotContains(page, f'action="{self.check_in}"')
        self.assertNotContains(page, "Cancel booking")
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.checked_in_at, first)

    def test_cancelled_and_released_bookings_cannot_check_in(self):
        for status in (Booking.Status.CANCELLED, Booking.Status.RELEASED):
            with self.subTest(status=status):
                Booking.objects.filter(pk=self.booking.pk).update(status=status)
                response = self.post_at(self.check_in, self.start)
                self.assertEqual(response.status_code, 409)
                self.booking.refresh_from_db()
                self.assertEqual(self.booking.status, status)
                self.assertIsNone(self.booking.checked_in_at)

    def test_owner_and_student_role_required(self):
        self.client.logout()
        self.assertRedirects(self.client.post(self.check_in), f"{reverse('login')}?next={self.check_in}")
        for user, expected in ((self.other, 404), (self.staff, 403)):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertEqual(self.post_at(self.check_in, self.start).status_code, expected)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.RESERVED)
        self.assertIsNone(self.booking.checked_in_at)

    def test_check_in_requires_a_csrf_protected_post(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.get(self.check_in).status_code, 405)
        self.assertEqual(self.post_at(self.check_in, self.start, client=client).status_code, 403)
        with patch("bookings.views.now", return_value=self.start):
            client.get(self.detail)
        token = client.cookies["csrftoken"].value
        self.assertRedirects(
            self.post_at(self.check_in, self.start, client=client, data={"csrfmiddlewaretoken": token}),
            self.detail,
        )
