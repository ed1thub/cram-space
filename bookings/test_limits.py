from datetime import datetime, time, timedelta
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from rooms.models import Room, Slot

from .models import Booking, ReleaseEvent

LIMIT_REASON = "You already have 3 upcoming bookings. Cancel one or wait until one ends."
HOUR_REASON = "You already have a booking at this time."


class BookingLimitTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        members = Group.objects.create(name="Member")
        cls.member = User.objects.create_user(username="limit_member")
        cls.other = User.objects.create_user(username="limit_other")
        cls.member.groups.add(members)
        cls.other.groups.add(members)
        cls.day = timezone.localdate(timezone=ZoneInfo("Australia/Melbourne")) + timedelta(days=1)

    def setUp(self):
        self.client.force_login(self.member)
        self.url = reverse("bookings:confirm-type")

    def slot(self, hour, code="ML-16", day=None):
        campus = "Melbourne" if code.startswith("M") else "Sydney"
        start = datetime.combine(day or self.day, time(hour), tzinfo=ZoneInfo(f"Australia/{campus}"))
        room, _ = Room.objects.get_or_create(
            library_code=code, defaults={"name": code, "location": "Library", "capacity": 6},
        )
        return Slot.objects.get_or_create(room=room, starts_at=start, ends_at=start + timedelta(hours=1))[0]

    def book(self, hour, status=Booking.Status.RESERVED, **slot):
        return Booking.objects.create(slot=self.slot(hour, **slot), student=self.member, status=status)

    def criteria(self, hour, campus="M", action="reserve"):
        return {
            "campus": campus, "date": self.day.isoformat(), "start_hour": hour, "party_size": 6,
            "room_type": "max", "action": action, "confirmation_token": uuid4(),
        }

    def assertRejected(self, criteria, reason):
        count = Booking.objects.count()
        for response in (self.client.get(self.url, criteria), self.client.post(self.url, criteria)):
            self.assertContains(response, reason, status_code=409)
            self.assertNotContains(response, "no longer available", status_code=409)
        self.assertEqual(Booking.objects.count(), count)

    def test_fourth_upcoming_booking_is_rejected(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        self.book(9, day=yesterday)
        self.book(10, status=Booking.Status.CHECKED_IN, day=yesterday)
        self.book(9, status=Booking.Status.CANCELLED)
        self.book(10)
        self.book(11, status=Booking.Status.CHECKED_IN)
        self.slot(12)
        self.slot(13)
        third = self.criteria(12)
        first = self.client.post(self.url, third)
        self.assertEqual(first.status_code, 302)
        self.assertRejected(self.criteria(13), LIMIT_REASON)
        # A repeated confirmation still opens the third booking.
        self.assertEqual(self.client.post(self.url, third).url, first.url)

    def test_second_booking_in_same_hour_is_rejected(self):
        self.book(11)
        self.slot(11, "ML-17")
        self.slot(11, "SL-16")
        for campus in ("M", "S"):
            with self.subTest(campus=campus):
                self.assertRejected(self.criteria(11, campus), HOUR_REASON)

        claim_at = self.claimable(9)
        self.book(9, code="SL-16")
        with patch("bookings.views.now", return_value=claim_at):
            self.assertRejected(self.criteria(9, action="claim"), HOUR_REASON)

    def test_claim_is_allowed_at_the_limit(self):
        for hour in (10, 11, 12):
            self.book(hour)
        claim_at = self.claimable(9)
        with patch("bookings.views.now", return_value=claim_at), patch(
            "django.db.models.fields.timezone.now", return_value=claim_at,
        ):
            response = self.client.post(self.url, self.criteria(9, action="claim"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Booking.objects.active().for_student(self.member).count(), 4)
        claim = Booking.objects.for_student(self.member).get(slot__starts_at=claim_at - timedelta(minutes=20))
        original = Booking.objects.get(slot=claim.slot, student=self.other)
        self.assertEqual((claim.status, claim.slot.ends_at), (Booking.Status.CHECKED_IN, claim_at + timedelta(minutes=40)))
        self.assertEqual((original.status, original.release_event.reason), (Booking.Status.RELEASED, "Vacant."))

        # The claim counts: with one of the three cancelled, it still fills the limit.
        Booking.objects.for_student(self.member).filter(status=Booking.Status.RESERVED).first().delete()
        self.slot(13)
        with patch("bookings.views.now", return_value=claim_at):
            self.assertRejected(self.criteria(13), LIMIT_REASON)

    def claimable(self, hour):
        """Release a no-show's booking and return a moment at which it can be claimed."""
        slot = self.slot(hour)
        booking = Booking.objects.create(slot=slot, student=self.other, status=Booking.Status.RELEASED)
        with patch("django.db.models.fields.timezone.now", return_value=slot.starts_at + timedelta(minutes=15)):
            ReleaseEvent.objects.create(booking=booking, released_by=self.other, reason="Vacant.")
        return slot.starts_at + timedelta(minutes=20)
