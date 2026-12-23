from datetime import datetime, time, timedelta
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Booking, ReleaseEvent

from .models import Room, Slot


MELBOURNE = ZoneInfo("Australia/Melbourne")
SYDNEY = ZoneInfo("Australia/Sydney")


class LibraryBookingPolicyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        students, _ = Group.objects.get_or_create(name="Student")
        staff, _ = Group.objects.get_or_create(name="Staff")
        cls.student = User.objects.create_user(username="library_student")
        cls.holder = User.objects.create_user(username="library_slot_holder")
        cls.staff = User.objects.create_user(username="library_staff")
        cls.student.groups.add(students)
        cls.holder.groups.add(students)
        cls.staff.groups.add(staff)

        day = timezone.localdate(timezone=MELBOURNE) + timedelta(days=1)
        cls.starts_at = datetime.combine(day, time(14), tzinfo=MELBOURNE)
        cls.sydney_start = cls.starts_at.replace(tzinfo=SYDNEY)
        cls.before_start = cls.starts_at - timedelta(hours=1)
        cls.pods = [
            cls.create_slot(f"ML-{number:02d}", 2, cls.starts_at)
            for number in range(1, 8)
        ]
        cls.squad = cls.create_slot("ML-08", 4, cls.starts_at)
        cls.max_room = cls.create_slot("ML-16", 6, cls.starts_at)
        cls.sydney_squad = cls.create_slot("SL-08", 4, cls.sydney_start)
        cls.sydney_pod = cls.create_slot("SL-01", 2, cls.sydney_start)
        cls.next_squad = cls.create_slot("ML-09", 4, cls.starts_at + timedelta(hours=1))

    @classmethod
    def create_slot(cls, code, capacity, starts_at):
        room = Room.objects.create(
            library_code=code, name=code, location="Library", capacity=capacity,
        )
        return Slot.objects.create(
            room=room, starts_at=starts_at, ends_at=starts_at + timedelta(hours=1),
        )

    def setUp(self):
        self.client.force_login(self.student)

    def search(self, party_size, campus="M"):
        filters = {
            "date": self.starts_at.date().isoformat(),
            "party_size": party_size,
            "campus": campus,
        }
        with patch("rooms.availability.now", return_value=self.before_start):
            browser = self.client.get(reverse("rooms:search"), filters)
            api = self.client.get(reverse("availability-api"), filters)

        self.assertEqual(browser.status_code, 200)
        return browser, api

    def request_data(self, slot, action, data):
        starts_at = slot.starts_at.astimezone(MELBOURNE)
        return {
            "campus": slot.room.library_campus, "date": starts_at.date().isoformat(), "start_hour": starts_at.hour,
            "room_type": slot.room.library_type, "action": action, "confirmation_token": uuid4(), **data,
        }

    def reserve(self, slot, data):
        with (
            patch("rooms.availability.now", return_value=self.before_start),
            patch("django.db.models.fields.timezone.now", return_value=self.before_start),
        ):
            return self.client.post(reverse("bookings:confirm-type"), self.request_data(slot, "reserve", data))

    def book_pods(self, pods):
        return [
            Booking.objects.create(
                slot=slot,
                student=self.holder,
                party_size=1,
                status=Booking.Status.CHECKED_IN if index == 0 else Booking.Status.RESERVED,
            )
            for index, slot in enumerate(pods)
        ]

    def test_search_opens_on_the_next_day_with_open_slots(self):
        opening_date = lambda: self.client.get(reverse("rooms:search")).context["form"].initial["date"]
        self.assertEqual(opening_date(), self.starts_at.date())
        Slot.objects.update(is_blocked=True)
        self.assertEqual(opening_date(), timezone.localdate(timezone=MELBOURNE))

    def test_party_size_matrix_matches_html_and_json(self):
        pod_rows = [(14, "pod", 7)]
        squad_rows = [(14, "squad", 1), (14, "max", 1), (15, "squad", 1)]
        max_rows = [(14, "max", 1)]
        for party_size, expected in (
            (1, pod_rows), (2, pod_rows),
            (3, squad_rows), (4, squad_rows),
            (5, max_rows), (6, max_rows),
        ):
            with self.subTest(party_size=party_size):
                browser, api = self.search(party_size)
                self.assertEqual(api.status_code, 200)
                slots = api.json()["slots"]
                reservable = [(datetime.fromisoformat(slot["starts_at"]).hour, slot["room_type"], slot["reserve_count"])
                              for slot in slots if "reserve" in slot["eligible_actions"]]
                self.assertEqual(reservable, expected)
                browser_rows = [(window["starts_at"].hour, row["room_type"], row["reserve_count"])
                                for window in browser.context["windows"] for row in window["categories"]]
                self.assertEqual(browser_rows, expected)
                for slot in (*self.pods, self.squad, self.next_squad, self.max_room, self.sydney_squad):
                    self.assertNotContains(browser, slot.room.library_code)
                    self.assertNotContains(api, slot.room.library_code)
                self.assertNotContains(api, self.holder.username)
                self.assertNotContains(api, '"party_size":')

        for party_size in (0, 7):
            with self.subTest(party_size=party_size):
                browser, api = self.search(party_size)
                self.assertIn("party_size", browser.context["form"].errors)
                self.assertEqual(api.status_code, 400)

    def test_squad_fallback_requires_seven_booked_pods_in_same_campus_and_hour(self):
        self.book_pods(self.pods[:-1])
        last_pod = self.pods[-1]
        for pod_state in ("free", "blocked", "released", "missing"):
            with self.subTest(pod_state=pod_state):
                if pod_state == "blocked":
                    Slot.objects.filter(pk=last_pod.pk).update(is_blocked=True)
                elif pod_state == "released":
                    Slot.objects.filter(pk=last_pod.pk).update(is_blocked=False)
                    Booking.objects.create(
                        slot=last_pod, student=self.holder,
                        status=Booking.Status.RELEASED, party_size=1,
                    )
                elif pod_state == "missing":
                    last_pod.bookings.all().delete()
                    last_pod.delete()
                browser, api = self.search(2)
                self.assertNotContains(browser, 'name="room_type" value="squad"')
                self.assertNotIn(
                    "squad",
                    {slot["room_type"] for slot in api.json()["slots"] if "reserve" in slot["eligible_actions"]},
                )

        restored = Slot.objects.create(
            room=self.pods[-1].room, starts_at=self.starts_at,
            ends_at=self.starts_at + timedelta(hours=1),
        )
        self.book_pods([restored])
        for campus, expected in (("M", {"squad"}), ("S", {"pod"})):
            with self.subTest(campus=campus):
                browser, api = self.search(2, campus)
                self.assertEqual(
                    {slot["room_type"] for slot in api.json()["slots"] if "reserve" in slot["eligible_actions"]},
                    expected,
                )
                self.assertEqual('name="room_type" value="squad"' in browser.content.decode(), campus == "M")

    def test_small_party_fallback_rechecks_before_write(self):
        pod_bookings = self.book_pods(self.pods)
        last_pod_booking = pod_bookings[-1]
        _, api = self.search(2)
        self.assertIn(
            "squad",
            {slot["room_type"] for slot in api.json()["slots"] if "reserve" in slot["eligible_actions"]},
        )

        canceller = Client()
        canceller.force_login(self.holder)
        cancel = reverse("bookings:cancel", args=[last_pod_booking.pk])
        self.assertEqual(canceller.post(cancel).status_code, 302)
        response = self.reserve(self.squad, {"party_size": 2})
        self.assertEqual(response.status_code, 409)
        self.assertFalse(Booking.objects.filter(slot=self.squad).exists())

        replacement = Booking.objects.create(slot=self.pods[-1], student=self.holder, party_size=1)
        self.assertEqual(self.reserve(self.squad, {"party_size": 2}).status_code, 302)
        booking = Booking.objects.get(slot=self.squad)
        self.assertEqual(booking.party_size, 2)
        replacement_cancel = reverse("bookings:cancel", args=[replacement.pk])
        self.assertEqual(canceller.post(replacement_cancel).status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.RESERVED)

    def test_unrepresentable_calendar_date_returns_validation_error(self):
        for campus in ("M", "S"):
            with self.subTest(campus=campus):
                params = {"date": "0001-01-01", "campus": campus, "party_size": 2}
                api = self.client.get(reverse("availability-api"), params)
                self.assertEqual(api.status_code, 400)
                self.assertEqual(api.json()["errors"]["date"][0]["code"], "invalid")
                browser = self.client.get(reverse("rooms:search"), params)
                self.assertContains(browser, "Choose a date within the library schedule.")

    def test_direct_reservation_rejects_invalid_or_ineligible_sizes(self):
        for data in ({}, {"party_size": 0}, {"party_size": 7}, {"party_size": 1, "min_capacity": 2}):
            with self.subTest(data=data):
                self.assertEqual(self.reserve(self.pods[0], data).status_code, 400)
        for slot, party_size in ((self.pods[0], 3), (self.squad, 2), (self.max_room, 2)):
            with self.subTest(slot=slot.pk, party_size=party_size):
                self.assertEqual(self.reserve(slot, {"party_size": party_size}).status_code, 409)

        self.assertFalse(Booking.objects.exists())
        self.assertEqual(self.reserve(self.pods[0], {"min_capacity": 2}).status_code, 302)
        self.assertEqual(Booking.objects.get(slot=self.pods[0]).party_size, 2)

    def test_final_slot_claim_uses_new_party_size_and_respects_original_end(self):
        starts_at = self.starts_at.replace(hour=17)
        slot = self.create_slot("ML-17", 6, starts_at)
        original = Booking.objects.create(
            slot=slot, student=self.holder, status=Booking.Status.RELEASED, party_size=4,
        )
        release_time = starts_at + timedelta(minutes=15)
        with patch("django.db.models.fields.timezone.now", return_value=release_time):
            ReleaseEvent.objects.create(
                booking=original, released_by=self.staff, reason="Vacant on inspection.",
            )
        claim = reverse("bookings:confirm-type")

        for party_size, instant in ((2, release_time), (3, slot.ends_at)):
            with self.subTest(party_size=party_size, instant=instant):
                with patch("bookings.views.now", return_value=instant):
                    self.assertEqual(self.client.post(claim, self.request_data(slot, "claim", {"party_size": party_size})).status_code, 409)

        claim_time = slot.ends_at - timedelta(seconds=1)
        with (
            patch("bookings.views.now", return_value=claim_time),
            patch("django.db.models.fields.timezone.now", return_value=claim_time),
        ):
            self.assertEqual(self.client.post(claim, self.request_data(slot, "claim", {"party_size": 3})).status_code, 302)
        booking = Booking.objects.get(slot=slot, student=self.student)
        self.assertEqual(booking.party_size, 3)
        self.assertEqual(booking.status, Booking.Status.CHECKED_IN)
        self.assertEqual(booking.slot.ends_at, starts_at.replace(hour=18))
