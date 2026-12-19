from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from bookings.models import Booking

from .models import Room, Slot


MELBOURNE = ZoneInfo("Australia/Melbourne")
SYDNEY = ZoneInfo("Australia/Sydney")


class AvailabilityAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        student_group, _ = Group.objects.get_or_create(name="Student")
        staff_group, _ = Group.objects.get_or_create(name="Staff")
        cls.student = User.objects.create_user(username="availability_student")
        cls.student.groups.add(student_group)
        cls.holder = User.objects.create_user(
            username="private_booking_holder",
            first_name="PrivateGivenName",
            last_name="PrivateFamilyName",
        )
        cls.holder.groups.add(student_group)
        cls.staff = User.objects.create_user(username="availability_staff")
        cls.staff.groups.add(staff_group)
        cls.room = Room.objects.create(
            library_code="ML-16", name="Quiet room", location="Level 1", capacity=6,
        )
        cls.start = datetime(2027, 1, 5, 11, tzinfo=MELBOURNE)

    def setUp(self):
        self.url = reverse("availability-api")
        self.params = {"date": self.start.date().isoformat(), "min_capacity": 4}
        self.client.force_login(self.student)

    def create_slot(self, starts_at, *, room=None, blocked=False):
        return Slot.objects.create(
            room=room or self.room,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(hours=1),
            is_blocked=blocked,
        )

    def test_search_matches_browser_and_omits_booking_holder(self):
        small_room = Room.objects.create(
            library_code="ML-01", name="Small room", location="Level 2", capacity=2,
        )
        self.create_slot(self.start, room=small_room)
        self.create_slot(self.start + timedelta(days=1))
        started = self.create_slot(self.start)
        available = self.create_slot(self.start + timedelta(hours=1))
        blocked = self.create_slot(self.start + timedelta(hours=2), blocked=True)
        reserved = self.create_slot(self.start + timedelta(hours=3))
        checked_in = self.create_slot(self.start - timedelta(hours=1))
        cancelled = self.create_slot(self.start + timedelta(hours=4))
        released = self.create_slot(self.start - timedelta(hours=2))
        for slot, booking_status in (
            (reserved, Booking.Status.RESERVED),
            (checked_in, Booking.Status.CHECKED_IN),
            (cancelled, Booking.Status.CANCELLED),
            (released, Booking.Status.RELEASED),
        ):
            Booking.objects.create(slot=slot, student=self.holder, status=booking_status)

        with patch("rooms.availability.now", return_value=self.start):
            api = self.client.get(self.url, self.params)
            browser = self.client.get(reverse("rooms:search"), self.params)

        self.assertEqual(api.status_code, 200)
        slots = api.json()["slots"]
        results = [(row["starts_at"], next(label for label, count in row["counts"].items() if count)) for row in slots]
        self.assertEqual(results, [
            (released.starts_at.isoformat(), "Unavailable"),
            (checked_in.starts_at.isoformat(), "Taken"),
            (started.starts_at.isoformat(), "Unavailable"),
            (available.starts_at.isoformat(), "Available"),
            (blocked.starts_at.isoformat(), "Blocked"),
            (reserved.starts_at.isoformat(), "Taken"),
            (cancelled.starts_at.isoformat(), "Available"),
        ])
        self.assertEqual(
            results,
            [(slot.starts_at.astimezone(MELBOURNE).isoformat(), slot.availability) for slot in browser.context["slots"]],
        )
        self.assertEqual(
            slots[3],
            {
                "room_type": "max",
                "capacity": 6,
                "starts_at": available.starts_at.isoformat(),
                "ends_at": available.ends_at.isoformat(),
                "counts": {"Available": 1, "Available to claim": 0, "Blocked": 0, "Taken": 0, "Unavailable": 0},
                "reserve_count": 1,
                "claim_count": 0,
                "eligible_actions": ["reserve"],
            },
        )
        for slot in slots:
            self.assertEqual(set(slot), set(slots[3]))
            self.assertEqual(
                slot["eligible_actions"],
                ["reserve"] if slot["reserve_count"] else [],
            )
        for value in (self.holder.username, self.holder.first_name, self.holder.last_name, self.room.name, self.room.library_code, self.room.location):
            self.assertNotContains(api, value)
            self.assertNotContains(browser, value)

    def test_date_filter_uses_campus_local_hours_in_winter_and_summer(self):
        sydney_room = Room.objects.create(
            library_code="SL-16", name="Sydney room", location="Library", capacity=6,
        )
        for month, offset in ((7, "+10:00"), (10, "+11:00")):
            campus_slots = {}
            for campus, zone, room in (("M", MELBOURNE, self.room), ("S", SYDNEY, sydney_room)):
                start = datetime(2027, month, 5, 9, tzinfo=zone)
                first = self.create_slot(start, room=room)
                last = self.create_slot(start.replace(hour=17), room=room)
                self.create_slot(start.replace(hour=8), room=room)
                self.create_slot(start.replace(hour=18), room=room)
                campus_slots[campus] = start, first, last

            for campus, (start, first, last) in campus_slots.items():
                with self.subTest(month=month, campus=campus):
                    day = start.date().isoformat()
                    response = self.client.get(self.url, {
                        "date": day, "party_size": 4, "campus": campus,
                    })
                    self.assertEqual(response.status_code, 200)
                    results = response.json()["slots"]
                    self.assertEqual(len(results), 2)
                    self.assertEqual(results[0]["starts_at"], f"{day}T09:00:00{offset}")
                    self.assertEqual(results[1]["ends_at"], f"{day}T18:00:00{offset}")

    def test_valid_search_without_matches_returns_empty_list(self):
        response = self.client.get(self.url, self.params)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"slots": []})

    def test_missing_or_invalid_filters_return_field_errors(self):
        for params, codes in (
            ({}, {"date": "required", "party_size": "required"}),
            ({"date": "bad-date", "min_capacity": 0},
             {"date": "invalid", "party_size": "min_value"}),
        ):
            with self.subTest(params=params):
                response = self.client.get(self.url, params)

                self.assertEqual(response.status_code, 400)
                self.assertEqual(set(response.json()), {"errors"})
                self.assertEqual(
                    {field: errors[0]["code"] for field, errors in response.json()["errors"].items()},
                    codes,
                )

    def test_signed_out_request_cannot_read_room_data(self):
        self.create_slot(self.start + timedelta(hours=1))
        self.client.logout()

        response = self.client.get(self.url, self.params)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(set(response.json()), {"detail"})
        self.assertNotContains(response, self.room.name, status_code=403)

    def test_staff_roleless_and_mixed_accounts_are_denied(self):
        roleless = User.objects.create_user(username="availability_roleless")
        mixed = User.objects.create_user(username="availability_mixed")
        mixed.groups.add(self.student.groups.get(), self.staff.groups.get())

        for user in (self.staff, roleless, mixed):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                response = self.client.get(self.url, self.params)

                self.assertEqual(response.status_code, 403)
                self.assertEqual(set(response.json()), {"detail"})

    def test_availability_is_read_only_and_not_stored_in_caches(self):
        slot = self.create_slot(self.start + timedelta(hours=1))
        booking = Booking.objects.create(slot=slot, student=self.holder)

        for method in (self.client.post, self.client.put, self.client.patch, self.client.delete):
            with self.subTest(method=method.__name__):
                self.assertEqual(method(self.url, self.params).status_code, 405)

        response = self.client.get(self.url, self.params)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertIn("private", response.headers["Cache-Control"])
        self.assertEqual(Slot.objects.count(), 1)
        self.assertEqual(Booking.objects.count(), 1)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.RESERVED)
