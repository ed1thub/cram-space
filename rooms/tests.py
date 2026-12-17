from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from .models import Room, Slot


class RoomModelTests(TestCase):

    def test_create_valid_room(self):
        room = Room.objects.create(
            name="Study Room A",
            location="Building A",
            capacity=6,
        )

        self.assertEqual(room.name, "Study Room A")
        self.assertEqual(room.capacity, 6)
        self.assertEqual(str(room), "Study Room A")

    def test_zero_capacity_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Room.objects.create(
                    name="Invalid Room",
                    location="Building A",
                    capacity=0,
                )

    def test_negative_capacity_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Room.objects.create(
                    name="Invalid Room",
                    location="Building A",
                    capacity=-1,
                )

class SlotModelTests(TestCase):

    def setUp(self):
        self.room = Room.objects.create(
            name="Study Room A",
            location="Building A",
            capacity=6,
        )

        self.start = timezone.now().replace(minute=0, second=0, microsecond=0) + timedelta(days=1)
        self.end = self.start + timedelta(minutes=60)

    def test_create_valid_slot(self):
        slot = Slot(
            room=self.room,
            starts_at=self.start,
            ends_at=self.end,
        )

        slot.full_clean()
        slot.save()

        self.assertFalse(slot.is_blocked)
        self.assertEqual(slot.room, self.room)
        self.assertEqual(
            slot.ends_at - slot.starts_at,
            timedelta(minutes=60),
        )

    def test_duplicate_slot_start_rejected(self):
        Slot.objects.create(
            room=self.room,
            starts_at=self.start,
            ends_at=self.end,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Slot.objects.create(
                    room=self.room,
                    starts_at=self.start,
                    ends_at=self.end,
                )

    def test_end_before_start_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Slot.objects.create(
                    room=self.room,
                    starts_at=self.start,
                    ends_at=self.start - timedelta(minutes=60),
                )

    def test_invalid_slot_duration_rejected(self):
        slot = Slot(
            room=self.room,
            starts_at=self.start,
            ends_at=self.start + timedelta(minutes=30),
        )

        with self.assertRaises(ValidationError):
            slot.full_clean()

    def test_overlapping_slot_rejected(self):
        Slot.objects.create(
            room=self.room,
            starts_at=self.start,
            ends_at=self.end,
        )

        overlapping_slot = Slot(
            room=self.room,
            starts_at=self.start + timedelta(minutes=30),
            ends_at=self.end + timedelta(minutes=30),
        )

        with self.assertRaises(ValidationError):
            overlapping_slot.full_clean()

    def test_direct_writes_reject_off_grid_and_wrong_duration(self):
        slot = Slot.objects.create(room=self.room, starts_at=self.start, ends_at=self.end)
        for offset, duration in [
            (timedelta(minutes=30), timedelta(hours=1)),
            (timedelta(minutes=45), timedelta(minutes=15)),
            (timedelta(hours=1, microseconds=1), timedelta(hours=1)),
            (timedelta(hours=1), timedelta(minutes=30)),
        ]:
            with self.subTest(offset=offset, duration=duration):
                start = self.start + offset
                end = start + duration
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Slot.objects.create(room=self.room, starts_at=start, ends_at=end)
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Slot.objects.filter(pk=slot.pk).update(starts_at=start, ends_at=end)

        slot.refresh_from_db()
        self.assertEqual((slot.starts_at, slot.ends_at), (self.start, self.end))

    def test_elapsed_hour_across_melbourne_daylight_saving_end(self):
        melbourne = ZoneInfo("Australia/Melbourne")
        start = datetime(2027, 4, 4, 2, tzinfo=melbourne)
        end = start.replace(fold=1)
        slot = Slot(room=self.room, starts_at=start, ends_at=end)

        slot.full_clean()
        slot.save()
        slot.refresh_from_db()
        self.assertEqual(slot.starts_at, start.astimezone(UTC))
        self.assertEqual(slot.ends_at - slot.starts_at, timedelta(hours=1))

    def test_adjacent_slots_allowed(self):
        Slot.objects.create(
            room=self.room,
            starts_at=self.start,
            ends_at=self.end,
        )

        next_slot = Slot(
            room=self.room,
            starts_at=self.end,
            ends_at=self.end + timedelta(minutes=60),
        )

        next_slot.full_clean()
        next_slot.save()

        self.assertEqual(
            Slot.objects.filter(room=self.room).count(),
            2,
        )

    def test_same_time_different_rooms_allowed(self):
        another_room = Room.objects.create(
            name="Study Room B",
            location="Building A",
            capacity=8,
        )

        Slot.objects.create(
            room=self.room,
            starts_at=self.start,
            ends_at=self.end,
        )

        slot = Slot(
            room=another_room,
            starts_at=self.start,
            ends_at=self.end,
        )

        slot.full_clean()
        slot.save()

        self.assertEqual(Slot.objects.count(), 2)

class SeedRoomsTests(TestCase):

    def setUp(self):
        self.fixed_date = timezone.localdate()

        date_patch = patch(
            "rooms.management.commands.seed_rooms.timezone.localdate",
            return_value=self.fixed_date,
        )

        date_patch.start()
        self.addCleanup(date_patch.stop)

    def test_seed_rooms_creates_sample_data(self):
        call_command("seed_rooms", stdout=StringIO())

        self.assertEqual(Room.objects.count(), 40)
        self.assertEqual(Slot.objects.count(), 2520)

        for room in Room.objects.all():
            self.assertEqual(room.slots.count(), 63)

        for slot in Slot.objects.all():
            self.assertEqual(
                slot.ends_at - slot.starts_at,
                timedelta(minutes=60),
            )

            self.assertFalse(slot.is_blocked)
            self.assertTrue(timezone.is_aware(slot.starts_at))
            self.assertGreater(
                timezone.localtime(slot.starts_at).date(),
                self.fixed_date,
            )

    def test_seed_rooms_safe_rerun(self):
        call_command("seed_rooms", stdout=StringIO())
        call_command("seed_rooms", stdout=StringIO())

        self.assertEqual(Room.objects.count(), 40)
        self.assertEqual(Slot.objects.count(), 2520)

    def test_seed_rooms_retains_existing_slots_when_room_details_match(self):
        call_command("seed_rooms", stdout=StringIO())
        original = Room.objects.get(library_code="ML-01")
        other = Room.objects.create(name=original.name, location=original.location, capacity=10)

        call_command("seed_rooms", stdout=StringIO())

        self.assertEqual(original.slots.count(), 63)
        self.assertFalse(other.slots.exists())
        self.assertEqual(Room.objects.count(), 41)
        self.assertEqual(Slot.objects.count(), 2520)

    def test_seed_rooms_preserves_existing_data(self):
        call_command("seed_rooms", stdout=StringIO())

        room = Room.objects.get(library_code="ML-01")
        room.location = "Updated library location"
        room.save()

        slot = room.slots.first()
        slot.is_blocked = True
        slot.save()

        call_command("seed_rooms", stdout=StringIO())

        room.refresh_from_db()
        slot.refresh_from_db()

        self.assertEqual(room.location, "Updated library location")
        self.assertTrue(slot.is_blocked)

        self.assertEqual(Room.objects.count(), 40)
        self.assertEqual(Slot.objects.count(), 2520)
