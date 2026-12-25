from datetime import datetime, time, timedelta
from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.db.models import DateTimeField, Value
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from rooms.models import Room, Slot

from .models import Booking, ReleaseEvent


class StaffReleaseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        student_role = Group.objects.create(name="Member")
        staff_role = Group.objects.create(name="Staff")
        cls.student = User.objects.create_user(username="no_show_student")
        cls.staff = User.objects.create_user(username="release_staff")
        cls.mixed = User.objects.create_user(username="release_mixed")
        cls.student.groups.add(student_role)
        cls.staff.groups.add(staff_role)
        cls.mixed.groups.add(student_role, staff_role)
        cls.room = Room.objects.create(name="Study room", location="Library", capacity=4, library_code="ML-08")
        tomorrow = timezone.localdate() + timedelta(days=1)
        cls.start = timezone.make_aware(datetime.combine(tomorrow, time(10)))
        cls.booking = cls.create_booking(cls.start)

    @classmethod
    def create_booking(cls, start):
        slot = Slot.objects.create(room=cls.room, starts_at=start, ends_at=start + timedelta(hours=1))
        return Booking.objects.create(slot=slot, student=cls.student)

    def setUp(self):
        self.client.force_login(self.staff)
        self.release_url = f"/bookings/staff/{self.booking.pk}/release/"
        self.grace_end = self.start + timedelta(minutes=15)
        self.filters = {"date": self.start.date().isoformat(), "min_capacity": 4}
        self.data = {"vacancy_confirmed": "on", "reason": "  Vacant on inspection.  "}

    def post_at(self, instant, *, url=None, data=None, client=None, audit_time=None):
        with patch("bookings.views.Now", return_value=Value(instant, output_field=DateTimeField())), patch(
            "django.db.models.fields.timezone.now", return_value=audit_time or instant,
        ):
            return (client or self.client).post(
                url or self.release_url, self.data if data is None else data,
            )

    def test_reason_longer_than_500_characters_is_rejected(self):
        response = self.post_at(self.grace_end, data={**self.data, "reason": "x" * 501})
        self.assertContains(response, "at most 500 characters", status_code=400)
        self.assertFalse(ReleaseEvent.objects.exists())

    def test_staff_schedule_links_only_to_an_overdue_reservation(self):
        schedule = reverse("rooms:staff-schedule")
        for clock, eligible in ((self.start, False), (self.grace_end, True)):
            with self.subTest(clock=clock), patch(
                "rooms.views.Now", return_value=Value(clock, output_field=DateTimeField()),
            ):
                response = self.client.get(schedule, self.filters)
                assertion = self.assertContains if eligible else self.assertNotContains
                assertion(response, f'href="{self.release_url}"')
                self.assertNotContains(response, self.student.username)
        self.assertFalse(ReleaseEvent.objects.exists())

    def test_schedule_identifies_same_name_rooms_and_their_release_actions(self):
        upstairs = Room.objects.create(name=self.room.name, location="Level 2", capacity=4, library_code="ML-09")
        slot = Slot.objects.create(
            room=upstairs, starts_at=self.start, ends_at=self.start + timedelta(hours=1),
        )
        other = Booking.objects.create(slot=slot, student=self.student)

        with patch(
            "rooms.views.Now", return_value=Value(self.grace_end, output_field=DateTimeField()),
        ):
            response = self.client.get(reverse("rooms:staff-schedule"), self.filters)
            self.assertEqual(response.context["overdue_count"], 2)
            for booking, code, location in ((self.booking, "ML-08", "Library"), (other, "ML-09", "Level 2")):
                self.assertContains(response, f'aria-label="Open {code} no-show"')
                log = self.client.get(reverse("rooms:staff-schedule"), {
                    **self.filters, "category": "squad", "room": code,
                })
                url = reverse("bookings:staff-release", args=[booking.pk])
                self.assertContains(log, f"{code} booking log")
                self.assertContains(log, f'href="{url}"')
                self.assertContains(log, f'aria-label="Review overdue reservation for {code}, {location}, 10:00 AM {self.start.tzname()}"')

    def test_successful_student_check_in_prevents_later_staff_release(self):
        owner = Client()
        owner.force_login(self.student)
        check_in_url = reverse("bookings:check-in", args=[self.booking.pk])
        check_in_at = self.grace_end - timedelta(milliseconds=1)
        self.assertRedirects(
            self.post_at(check_in_at, url=check_in_url, data={}, client=owner),
            reverse("bookings:detail", args=[self.booking.pk]),
        )

        self.assertEqual(self.post_at(self.grace_end).status_code, 409)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CHECKED_IN)
        self.assertEqual(self.booking.checked_in_at, check_in_at)
        self.assertFalse(ReleaseEvent.objects.exists())

    def test_release_at_grace_cutoff_retains_booking_and_records_audit(self):
        slot_id = self.booking.slot_id
        end = self.booking.slot.ends_at
        response = self.post_at(self.grace_end)
        self.assertRedirects(response, self.release_url)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.RELEASED)
        self.assertEqual(self.booking.student_id, self.student.pk)
        self.assertEqual(self.booking.slot_id, slot_id)
        self.assertEqual(self.booking.slot.ends_at, end)
        event = ReleaseEvent.objects.get(booking=self.booking)
        self.assertEqual(event.released_by, self.staff)
        self.assertEqual(event.released_at, self.grace_end)
        self.assertEqual(event.reason, "Vacant on inspection.")
        User.objects.filter(pk=self.staff.pk).update(first_name="Sam", last_name="Desk")
        audit = self.client.get(self.release_url)
        self.assertContains(audit, f"Sam Desk ({self.staff.username})")
        self.assertContains(audit, event.reason)
        self.assertContains(audit, "10:15")

        self.client.force_login(self.student)
        history = self.client.get(reverse("bookings:history"))
        self.assertContains(history, "Released")
        self.assertNotContains(history, event.reason)
        with patch("rooms.availability.now", return_value=self.grace_end):
            slots = self.client.get(reverse("availability-api"), self.filters).json()["slots"]
        self.assertEqual(slots[0]["eligible_actions"], [])
        self.assertFalse(Booking.objects.active().filter(slot_id=slot_id).exists())

    def test_staff_can_release_just_before_slot_end(self):
        instant = self.booking.slot.ends_at - timedelta(milliseconds=1)
        self.assertEqual(self.post_at(instant).status_code, 302)
        self.assertEqual(ReleaseEvent.objects.get().released_at, instant)

    def test_release_rejects_outside_window(self):
        for instant in (
            self.grace_end - timedelta(milliseconds=1),
            self.booking.slot.ends_at,
            self.booking.slot.ends_at + timedelta(seconds=1),
        ):
            with self.subTest(instant=instant):
                self.assertEqual(self.post_at(instant).status_code, 409)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.RESERVED)
        self.assertFalse(ReleaseEvent.objects.exists())

    def test_release_requires_explicit_vacancy_and_reason(self):
        for payload, first_invalid in (
            ({}, "vacancy_confirmed"),
            ({"reason": "No show."}, "vacancy_confirmed"),
            ({"vacancy_confirmed": "false", "reason": "No show."}, "vacancy_confirmed"),
            ({"vacancy_confirmed": "0", "reason": "No show."}, "vacancy_confirmed"),
            ({"vacancy_confirmed": "on", "reason": " "}, "reason"),
        ):
            with self.subTest(payload=payload):
                response = self.post_at(self.grace_end, data=payload)
                self.assertContains(response, "autofocus", count=1, status_code=400)
                self.assertTrue(response.context["form"].fields[first_invalid].widget.attrs["autofocus"])
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.RESERVED)
        self.assertFalse(ReleaseEvent.objects.exists())

    def test_checked_in_and_cancelled_bookings_cannot_be_released(self):
        for status in (Booking.Status.CHECKED_IN, Booking.Status.CANCELLED):
            with self.subTest(status=status):
                Booking.objects.filter(pk=self.booking.pk).update(status=status)
                self.assertEqual(self.post_at(self.grace_end).status_code, 409)
                self.booking.refresh_from_db()
                self.assertEqual(self.booking.status, status)
        self.assertFalse(ReleaseEvent.objects.exists())

    def test_repeat_release_preserves_the_original_audit(self):
        self.assertEqual(self.post_at(self.grace_end).status_code, 302)
        repeat = self.post_at(
            self.grace_end + timedelta(minutes=1), data={**self.data, "reason": "Edited reason"},
        )
        self.assertContains(repeat, "Vacant on inspection.", status_code=409)
        event = ReleaseEvent.objects.get()
        self.assertEqual(event.released_at, self.grace_end)
        self.assertEqual(event.reason, "Vacant on inspection.")

    def test_failed_audit_insert_rolls_back_release(self):
        # A legacy inconsistency forces a real one-to-one constraint violation.
        prior_event = ReleaseEvent.objects.create(
            booking=self.booking, released_by=self.staff, reason="Existing audit record",
        )
        response = self.post_at(self.grace_end)
        self.assertContains(response, "The release record could not be saved.", status_code=409)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.RESERVED)
        self.assertEqual(ReleaseEvent.objects.get().pk, prior_event.pk)

    def test_audit_timestamp_at_slot_end_rolls_back_both_writes(self):
        response = self.post_at(
            self.booking.slot.ends_at - timedelta(milliseconds=1), audit_time=self.booking.slot.ends_at,
        )
        self.assertEqual(response.status_code, 409)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.RESERVED)
        self.assertFalse(ReleaseEvent.objects.exists())

    def test_release_and_audit_require_exclusive_staff_access(self):
        self.client.logout()
        self.assertRedirects(
            self.client.post(self.release_url, self.data), f"{reverse('login')}?next={self.release_url}",
        )
        for user in (self.student, self.mixed):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertEqual(self.client.get(self.release_url).status_code, 403)
                self.assertEqual(self.post_at(self.grace_end).status_code, 403)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.RESERVED)
        self.assertFalse(ReleaseEvent.objects.exists())

    def test_release_requires_csrf_and_get_does_not_mutate(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        self.assertEqual(self.post_at(self.grace_end, client=client).status_code, 403)
        with patch(
            "bookings.views.Now", return_value=Value(self.grace_end, output_field=DateTimeField()),
        ):
            response = client.get(self.release_url)
            self.assertContains(response, "Confirm the room is vacant")
            self.assertContains(response, "Check-in closed at 10:15 AM")
            self.assertContains(response, "Release closes at 11:00 AM")
        self.assertFalse(ReleaseEvent.objects.exists())
        token = client.cookies["csrftoken"].value
        response = self.post_at(
            self.grace_end, client=client, data={**self.data, "csrfmiddlewaretoken": token},
        )
        self.assertRedirects(response, self.release_url)
        self.assertEqual(ReleaseEvent.objects.get().booking_id, self.booking.pk)
