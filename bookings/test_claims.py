from datetime import datetime, time, timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.db.models import DateTimeField, Value
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from rooms.models import Room, Slot

from .models import Booking, ReleaseEvent


class RemainingTimeClaimTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        students = Group.objects.create(name="Member")
        staff = Group.objects.create(name="Staff")
        cls.original = User.objects.create_user(username="original_no_show")
        cls.claimant = User.objects.create_user(username="eligible_claimant")
        cls.other = User.objects.create_user(username="second_claimant")
        cls.staff = User.objects.create_user(username="release_actor")
        for student in (cls.original, cls.claimant, cls.other):
            student.groups.add(students)
        cls.staff.groups.add(staff)
        room = Room.objects.create(name="Claim room", location="Library", capacity=4, library_code="ML-08")
        tomorrow = timezone.localdate() + timedelta(days=1)
        cls.start = timezone.make_aware(datetime.combine(tomorrow, time(10)))
        cls.slot = Slot.objects.create(
            room=room, starts_at=cls.start, ends_at=cls.start + timedelta(hours=1),
        )
        cls.booking = Booking.objects.create(slot=cls.slot, student=cls.original)
        cls.release_at = cls.start + timedelta(minutes=15)
        cls.claim_at = cls.start + timedelta(minutes=20)

    def setUp(self):
        self.client.force_login(self.claimant)
        self.claim_url = reverse("bookings:confirm-type")
        self.search_url = reverse("rooms:search")
        self.json_url = reverse("availability-api")
        self.filters = {"date": self.start.date().isoformat(), "campus": "M", "party_size": 4}

    def staff_release(self):
        staff = Client()
        staff.force_login(self.staff)
        url = reverse("bookings:staff-release", args=[self.booking.pk])
        clock = Value(self.release_at, output_field=DateTimeField())
        with patch("bookings.views.Now", return_value=clock), patch(
            "django.db.models.fields.timezone.now", return_value=self.release_at,
        ):
            response = staff.post(url, {"vacancy_confirmed": "on", "reason": "Vacant on inspection."})
        self.assertRedirects(response, url)
        return ReleaseEvent.objects.get(booking=self.booking)

    def post_claim(self, *, instant=None, insert_at=None, client=None, data=None):
        instant = instant or self.claim_at
        with patch("bookings.views.now", return_value=instant), patch(
            "django.db.models.fields.timezone.now", return_value=insert_at or instant,
        ):
            return (client or self.client).post(self.claim_url, {
                **self.filters, "start_hour": 10, "room_type": "squad", "action": "claim",
                "confirmation_token": uuid4(), **(data or {}),
            })

    def test_claim_after_staff_release_preserves_the_slot_and_history(self):
        event = self.staff_release()
        response = self.post_claim(data={"student_id": self.original.pk})

        claimed = Booking.objects.get(slot=self.slot, student=self.claimant)
        self.assertRedirects(response, reverse("bookings:detail", args=[claimed.pk]))
        self.assertEqual(claimed.status, Booking.Status.CHECKED_IN)
        self.assertEqual(claimed.checked_in_at, self.claim_at)
        self.assertEqual(claimed.slot.ends_at, self.slot.ends_at)
        self.assertContains(self.client.get(reverse("bookings:history")), "Checked In")
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.RELEASED)
        self.assertEqual(self.booking.slot_id, self.slot.pk)
        self.assertEqual(self.booking.release_event.pk, event.pk)
        self.assertEqual(self.booking.release_event.released_at, self.release_at)
        self.assertEqual(self.booking.release_event.reason, "Vacant on inspection.")
        self.assertEqual(Booking.objects.active().filter(slot=self.slot).count(), 1)

        self.client.force_login(self.original)
        self.assertContains(self.client.get(reverse("bookings:history")), "Released")
        self.assertEqual(self.client.get(reverse("bookings:detail", args=[claimed.pk])).status_code, 404)

    def test_browser_and_json_expose_claim_only_to_an_eligible_student(self):
        self.staff_release()
        with patch("rooms.availability.now", return_value=self.claim_at):
            browser = self.client.get(self.search_url, self.filters)
            self.assertContains(browser, f'action="{reverse("bookings:confirm-type")}"')
            self.assertContains(browser, 'name="party_size" value="4"')
            self.assertContains(browser, 'name="action" value="claim"')
            self.assertNotContains(browser, self.slot.room.library_code)
            slot, = self.client.get(self.json_url, self.filters).json()["slots"]
            self.assertEqual(slot["eligible_actions"], ["claim"])
            self.assertEqual(slot["claim_count"], 1)
            self.assertNotIn("id", slot)
            self.assertNotIn("room", slot)
            self.assertNotContains(self.client.get(self.search_url, self.filters), self.original.username)

            self.client.force_login(self.original)
            self.assertNotContains(self.client.get(self.search_url, self.filters), f'action="{reverse("bookings:confirm-type")}"')
            slot, = self.client.get(self.json_url, self.filters).json()["slots"]
            self.assertEqual(slot["eligible_actions"], [])
        self.assertEqual(self.post_claim().status_code, 409)

    def test_selection_card_and_button_show_the_remaining_time(self):
        self.staff_release()
        with patch("rooms.availability.now", return_value=self.claim_at):
            response = self.client.get(self.search_url, self.filters)
        self.assertContains(response, 'data-time="Now until 11:00 AM"')
        self.assertContains(response, '<dd data-pick="time">Now until 11:00 AM</dd>', html=True)
        self.assertNotContains(response, "10:00 to 11:00 AM")

    def test_claim_requires_a_recorded_release_that_has_already_happened(self):
        self.assertEqual(self.post_claim().status_code, 409)
        self.staff_release()
        self.assertEqual(self.post_claim(instant=self.release_at - timedelta(milliseconds=1)).status_code, 409)
        ReleaseEvent.objects.update(released_at=self.release_at - timedelta(milliseconds=1))
        self.assertEqual(self.post_claim().status_code, 409)
        ReleaseEvent.objects.all().delete()
        self.assertEqual(self.post_claim().status_code, 409)
        self.assertEqual(Booking.objects.count(), 1)

    def test_claim_closes_at_original_slot_end(self):
        self.staff_release()
        almost_end = self.slot.ends_at - timedelta(milliseconds=1)
        self.assertEqual(self.post_claim(instant=self.slot.ends_at).status_code, 409)
        self.assertEqual(self.post_claim(instant=almost_end, insert_at=self.slot.ends_at).status_code, 409)
        self.assertEqual(Booking.objects.count(), 1)

        response = self.post_claim(instant=almost_end)
        claimed = Booking.objects.get(student=self.claimant)
        self.assertRedirects(response, reverse("bookings:detail", args=[claimed.pk]))
        self.assertEqual(claimed.checked_in_at, almost_end)

    def test_blocked_slot_and_a_second_claim_are_rejected(self):
        self.staff_release()
        Slot.objects.filter(pk=self.slot.pk).update(is_blocked=True)
        self.assertEqual(self.post_claim().status_code, 409)
        Slot.objects.filter(pk=self.slot.pk).update(is_blocked=False)
        self.assertEqual(self.post_claim().status_code, 302)

        second = Client()
        second.force_login(self.other)
        rejected = self.post_claim(client=second)
        self.assertContains(rejected, "This slot is no longer available", status_code=409)
        self.assertContains(rejected, "This claim did not go through.", status_code=409)
        self.assertEqual(rejected.context["search_url"], reverse("rooms:search", query={**self.filters, "start_hour": 10}))
        with patch("rooms.availability.now", return_value=self.claim_at):
            slot, = second.get(self.json_url, self.filters).json()["slots"]
        self.assertEqual((slot["counts"]["Taken"], slot["eligible_actions"]), (1, []))
        self.assertEqual(Booking.objects.active().filter(slot=self.slot).count(), 1)
        self.assertEqual(ReleaseEvent.objects.count(), 1)

    def test_rejected_claim_with_invalid_search_filter_has_a_valid_return_link(self):
        rejected = self.post_claim(data={"min_capacity": "invalid"})
        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(
            rejected.context["search_url"],
            reverse("rooms:search", query={**self.filters, "party_size": 1, "start_hour": 10}),
        )
        self.assertFalse(Booking.objects.filter(slot=self.slot, student=self.claimant).exists())

    def test_claim_requires_student_access_and_a_csrf_protected_post(self):
        self.staff_release()
        signed_out = Client()
        self.assertRedirects(signed_out.post(self.claim_url), f"{reverse('login')}?next={self.claim_url}")
        self.client.force_login(self.staff)
        self.assertEqual(self.post_claim().status_code, 403)

        student = Client(enforce_csrf_checks=True)
        student.force_login(self.claimant)
        with patch("bookings.views.now", return_value=self.claim_at):
            preview = student.get(self.claim_url, {
                **self.filters, "start_hour": 10, "room_type": "squad", "action": "claim",
            })
        self.assertEqual(preview.status_code, 200)
        self.assertFalse(Booking.objects.filter(student=self.claimant).exists())
        self.assertEqual(self.post_claim(client=student).status_code, 403)
        with patch("rooms.availability.now", return_value=self.claim_at):
            student.get(self.search_url, self.filters)
        token = student.cookies["csrftoken"].value
        response = self.post_claim(client=student, data={"csrfmiddlewaretoken": token})
        claimed = Booking.objects.get(student=self.claimant)
        self.assertRedirects(response, reverse("bookings:detail", args=[claimed.pk]))
