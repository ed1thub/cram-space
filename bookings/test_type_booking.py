from datetime import datetime, time, timedelta
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from rooms.models import Room, Slot

from .models import Booking, ReleaseEvent


class TypeBookingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        students = Group.objects.create(name="Member")
        staff = Group.objects.create(name="Staff")
        cls.student = User.objects.create_user(username="time_finder_student")
        cls.other = User.objects.create_user(username="time_finder_other")
        cls.student.groups.add(students)
        cls.other.groups.add(students)
        cls.staff = User.objects.create_user(username="time_finder_staff")
        cls.staff.groups.add(staff)
        zone = ZoneInfo("Australia/Melbourne")
        cls.day = timezone.localdate(timezone=zone) + timedelta(days=1)
        cls.start = datetime.combine(cls.day, time(11), tzinfo=zone)
        cls.first = cls.create_slot("ML-16", 6, cls.start)
        cls.second = cls.create_slot("ML-17", 6, cls.start)
        cls.create_slot("SL-16", 6, cls.start)
        cls.create_slot("ML-18", 6, cls.start + timedelta(hours=1))

    @classmethod
    def create_slot(cls, code, capacity, start):
        room, _ = Room.objects.get_or_create(
            library_code=code,
            defaults={"name": code, "location": "Library", "capacity": capacity},
        )
        return Slot.objects.create(
            room=room, starts_at=start, ends_at=start + timedelta(hours=1),
        )

    def setUp(self):
        self.client.force_login(self.student)
        self.url = reverse("bookings:confirm-type")
        self.criteria = {
            "campus": "M", "date": self.day.isoformat(), "start_hour": 11,
            "party_size": 6, "room_type": "max", "action": "reserve", "confirmation_token": uuid4(),
        }

    def test_repeated_confirmation_returns_original_booking_even_after_cancellation(self):
        first = self.client.post(self.url, self.criteria)
        self.assertEqual(first.status_code, 302)
        repeat = self.client.post(self.url, self.criteria)
        self.assertEqual(repeat.status_code, 302)
        self.assertEqual(repeat.url, first.url)
        booking = Booking.objects.get(student=self.student)
        self.client.post(reverse("bookings:cancel", args=[booking.pk]))
        repeat = self.client.post(self.url, self.criteria)
        self.assertEqual(repeat.url, first.url)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)
        self.assertEqual(Booking.objects.count(), 1)

    def test_fresh_confirmation_allows_new_booking_and_tokens_are_owner_scoped(self):
        preview = self.client.get(self.url, self.criteria)
        token = preview.context["confirmation_token"]
        self.assertContains(preview, f'name="confirmation_token" value="{token}"')
        first = self.client.post(self.url, {**self.criteria, "confirmation_token": token})
        self.assertEqual(first.status_code, 302)
        later = {**self.criteria, "start_hour": 12}
        fresh = self.client.get(self.url, later).context["confirmation_token"]
        self.assertNotEqual(fresh, token)
        second = self.client.post(self.url, {**later, "confirmation_token": fresh})
        self.assertEqual(second.status_code, 302)
        self.assertNotEqual(first.url, second.url)
        self.assertEqual(Booking.objects.active().for_student(self.student).count(), 2)
        booking = Booking.objects.get(student=self.student, confirmation_token=fresh)
        self.client.post(reverse("bookings:cancel", args=[booking.pk]))
        self.client.force_login(self.other)
        third = self.client.post(self.url, {**self.criteria, "confirmation_token": token})
        self.assertEqual(third.status_code, 302)
        self.assertNotEqual(third.url, first.url)
        self.assertEqual(Booking.objects.filter(student=self.other).count(), 1)

    def test_confirmation_requires_valid_token(self):
        for token in (None, "not-a-uuid"):
            with self.subTest(token=token):
                criteria = {key: value for key, value in self.criteria.items() if key != "confirmation_token"}
                if token is not None:
                    criteria["confirmation_token"] = token
                self.assertEqual(self.client.post(self.url, criteria).status_code, 400)
        self.assertFalse(Booking.objects.exists())

    def test_confirmation_does_not_expose_room_id_and_assigns_on_post(self):
        preview = self.client.get(self.url, self.criteria)
        self.assertEqual(preview.status_code, 200)
        for code in ("ML-16", "ML-17", "SL-16"):
            self.assertNotContains(preview, code)
        self.assertFalse(Booking.objects.exists())

        # Even a forged physical-room preference cannot change allocation order.
        result = self.client.post(self.url, {
            **self.criteria, "slot_id": self.second.pk, "room": self.second.room_id,
        }, follow=True)
        booking = Booking.objects.get(student=self.student)
        self.assertEqual(booking.slot_id, self.first.pk)
        self.assertEqual(booking.party_size, 6)
        self.assertRedirects(result, reverse("bookings:detail", args=[booking.pk]))
        self.assertContains(result, "ML-16")
        self.assertContains(result, "Booking confirmed.")

    def test_unavailable_room_is_skipped_and_stale_confirmation_is_rechecked(self):
        self.assertEqual(self.client.get(self.url, self.criteria).status_code, 200)
        Slot.objects.filter(pk=self.first.pk).update(is_blocked=True)
        response = self.client.post(self.url, self.criteria)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Booking.objects.get(student=self.student).slot_id, self.second.pk)

        self.client.force_login(self.other)
        stale = self.client.post(self.url, self.criteria)
        self.assertEqual(stale.status_code, 409)
        for code in ("ML-16", "ML-17", "SL-16"):
            self.assertNotContains(stale, code, status_code=409)
        self.assertFalse(Booking.objects.filter(student=self.other).exists())

    def test_small_party_squad_fallback_rechecked_at_confirmation(self):
        squad = self.create_slot("ML-08", 4, self.start)
        pod_bookings = [
            Booking.objects.create(
                student=self.other, slot=self.create_slot(f"ML-{number:02d}", 2, self.start),
                party_size=2,
            )
            for number in range(1, 8)
        ]
        criteria = {**self.criteria, "room_type": "squad", "party_size": 2}
        self.assertEqual(self.client.get(self.url, criteria).status_code, 200)
        pod_bookings[-1].status = Booking.Status.CANCELLED
        pod_bookings[-1].save(update_fields=["status"])
        self.assertEqual(self.client.post(self.url, criteria).status_code, 409)
        self.assertFalse(Booking.objects.filter(student=self.student).exists())
        pod_bookings[-1].status = Booking.Status.RESERVED
        pod_bookings[-1].save(update_fields=["status"])
        self.assertEqual(self.client.post(self.url, criteria).status_code, 302)
        self.assertEqual(Booking.objects.get(student=self.student).slot_id, squad.pk)

    def test_removed_slot_links_cannot_book_without_a_confirmation_token(self):
        for action in ("reserve", "claim"):
            with self.subTest(action=action):
                response = self.client.post(f"/bookings/slots/{self.first.pk}/{action}/", {"party_size": 6})
                self.assertEqual(response.status_code, 404)
        self.assertFalse(Booking.objects.exists())

    def test_last_slot_claim_preserves_original_end_and_release(self):
        slot = self.create_slot("ML-02", 2, self.start.replace(hour=17))
        release = Booking.objects.create(
            student=self.other, slot=slot, status=Booking.Status.RELEASED, party_size=2,
        )
        release_time = slot.starts_at + timedelta(minutes=15)
        claim_time = release_time + timedelta(minutes=5)
        with patch("django.db.models.fields.timezone.now", return_value=release_time):
            event = ReleaseEvent.objects.create(booking=release, released_by=self.staff, reason="Vacant.")
        criteria = {**self.criteria, "room_type": "pod", "party_size": 2, "start_hour": 17, "action": "claim"}
        with patch("bookings.views.now", return_value=claim_time), patch(
            "django.db.models.fields.timezone.now", return_value=claim_time,
        ):
            response = self.client.post(self.url, criteria)
            repeat = self.client.post(self.url, criteria)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(repeat.status_code, 302)
        self.assertEqual(repeat.url, response.url)
        booking = Booking.objects.get(student=self.student)
        self.assertEqual(booking.status, Booking.Status.CHECKED_IN)
        self.assertEqual(booking.slot_id, slot.pk)
        self.assertEqual(booking.slot.ends_at, slot.ends_at)
        self.assertEqual(booking.checked_in_at, claim_time)
        event.refresh_from_db()
        self.assertEqual(event.booking_id, release.pk)
        self.assertEqual(event.released_at, release_time)

    def test_invalid_requests_and_role_enforcement(self):
        for changes in (
            {"room_type": "ML-16"}, {"start_hour": 18}, {"start_hour": ""},
            {"party_size": 7}, {"campus": "X"}, {"action": "delete"},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(self.client.post(self.url, {**self.criteria, **changes}).status_code, 400)
        self.assertFalse(Booking.objects.exists())
        staff = Client()
        staff.force_login(self.staff)
        self.assertEqual(staff.get(self.url, self.criteria).status_code, 403)
        self.assertEqual(staff.post(self.url, self.criteria).status_code, 403)
        student = Client(enforce_csrf_checks=True)
        student.force_login(self.student)
        self.assertEqual(student.post(self.url, self.criteria).status_code, 403)
