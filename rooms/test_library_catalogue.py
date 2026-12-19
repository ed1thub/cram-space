from collections import Counter
from datetime import UTC, datetime, timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase

from bookings.models import Booking, ReleaseEvent

from .forms import SlotCreateForm
from .library_policy import is_library_slot, library_day_bounds, library_timezone
from .models import Room, Slot


class LibraryCatalogueTests(TestCase):
    def test_library_catalogue_is_exact_and_seed_is_repeatable(self):
        legacy = Room.objects.create(name="Old room", location="Original wing", capacity=10)
        call_command("seed_rooms", stdout=StringIO())
        coded_room = Room.objects.get(library_code="ML-01")
        slot = coded_room.slots.first()
        Slot.objects.filter(pk=slot.pk).update(is_blocked=True)
        call_command("seed_rooms", stdout=StringIO())

        legacy.refresh_from_db()
        slot.refresh_from_db()
        self.assertIsNone(legacy.library_code)
        self.assertEqual(legacy.display_name, "Old room")
        self.assertTrue(slot.is_blocked)
        self.assertEqual(Room.objects.count(), 41)
        for campus in ("M", "S"):
            rooms = Room.objects.filter(library_code__startswith=campus).order_by("library_code")
            self.assertEqual(
                list(rooms.values_list("library_code", flat=True)),
                [f"{campus}L-{number:02d}" for number in range(1, 21)],
            )
            self.assertEqual(
                Counter((room.library_type, room.capacity) for room in rooms),
                {("pod", 2): 7, ("squad", 4): 8, ("max", 6): 5},
            )
            self.assertEqual(Slot.objects.filter(room__in=rooms).count(), 20 * 7 * 9)

    def test_codes_and_capacities_validate(self):
        for code, capacity in (("ML-00", 2), ("SL-21", 6), ("M3.01", 2), ("ML-01", 4)):
            with self.subTest(code=code, capacity=capacity):
                room = Room(name="Example", location="Library", capacity=capacity, library_code=code)
                with self.assertRaises(ValidationError):
                    room.full_clean()

    def test_library_hours_in_each_campus_and_season(self):
        for month, offset in ((1, 11), (7, 10)):
            for campus in ("M", "S"):
                for hour in (8, 9, 17, 18):
                    with self.subTest(month=month, campus=campus, hour=hour):
                        room, _ = Room.objects.get_or_create(
                            library_code=f"{campus}L-01",
                            defaults={"name": "Pod", "location": "Library", "capacity": 2},
                        )
                        zone = library_timezone(campus)
                        starts = datetime(2026, month, 12, hour, tzinfo=zone)
                        ends = starts.astimezone(UTC) + timedelta(hours=1)
                        slot = Slot(room=room, starts_at=starts, ends_at=ends)
                        opens, closes = library_day_bounds(starts.date(), campus)
                        self.assertEqual((opens.hour, closes.hour), (9, 18))
                        self.assertEqual(opens.utcoffset(), timedelta(hours=offset))
                        self.assertEqual(is_library_slot(slot), hour in (9, 17))

    def test_staff_form_opens_only_campus_local_hourly_slots(self):
        clock = datetime(2026, 1, 1, tzinfo=UTC)
        for month, offset in ((1, 11), (7, 10)):
            for campus in ("M", "S"):
                room, _ = Room.objects.get_or_create(
                    library_code=f"{campus}L-01",
                    defaults={"name": "Pod", "location": "Library", "capacity": 2},
                )
                for hour in (8, 9, 17, 18):
                    with self.subTest(month=month, campus=campus, hour=hour):
                        form = SlotCreateForm(data={
                            "room": room.pk,
                            "starts_at": f"2026-{month:02d}-12T{hour:02d}:00",
                        })
                        with patch("rooms.forms.timezone.now", return_value=clock):
                            valid = form.is_valid()
                        self.assertEqual(valid, hour in (9, 17), form.errors)
                        if valid:
                            slot = form.save(commit=False)
                            zone = library_timezone(campus)
                            start = slot.starts_at.astimezone(zone)
                            end = slot.ends_at.astimezone(zone)
                            self.assertEqual((start.hour, end.hour), (hour, hour + 1))
                            self.assertEqual(start.utcoffset(), timedelta(hours=offset))


class LibraryCatalogueMigrationTests(TransactionTestCase):
    def test_library_inventory_migration_preserves_legacy_rows(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        baseline = [("rooms", "0002_enforce_hourly_slots"), ("bookings", "0001_initial")]
        try:
            executor.migrate(baseline)
            old_apps = executor.loader.project_state(baseline).apps
            room = old_apps.get_model("rooms", "Room").objects.create(
                name="Old room", location="Original wing", capacity=10,
            )
            starts = datetime(2026, 7, 12, 0, tzinfo=UTC)
            slot = old_apps.get_model("rooms", "Slot").objects.create(
                room_id=room.pk, starts_at=starts, ends_at=starts + timedelta(hours=1),
            )
            student = get_user_model().objects.create(username="legacy_student")
            staff = get_user_model().objects.create(username="legacy_staff")
            booking = old_apps.get_model("bookings", "Booking").objects.create(
                slot_id=slot.pk, student_id=student.pk, status="released",
            )
            later_booking = old_apps.get_model("bookings", "Booking").objects.create(
                slot_id=slot.pk, student_id=student.pk, status="reserved",
            )
            release = old_apps.get_model("bookings", "ReleaseEvent").objects.create(
                booking_id=booking.pk, released_by_id=staff.pk, reason="Original audit",
            )

            MigrationExecutor(connection).migrate(latest)
            saved_room = Room.objects.get(pk=room.pk)
            saved_slot = Slot.objects.get(pk=slot.pk)
            saved_booking = Booking.objects.get(pk=booking.pk)
            saved_release = ReleaseEvent.objects.get(pk=release.pk)
            self.assertIsNone(saved_room.library_code)
            self.assertEqual(saved_slot.room_id, room.pk)
            self.assertEqual((saved_slot.starts_at, saved_slot.ends_at), (slot.starts_at, slot.ends_at))
            self.assertEqual((saved_booking.slot_id, saved_booking.student_id), (slot.pk, student.pk))
            self.assertEqual(saved_booking.status, "released")
            self.assertIsNone(saved_booking.confirmation_token)
            saved_later_booking = Booking.objects.get(pk=later_booking.pk)
            self.assertEqual(saved_later_booking.status, "reserved")
            self.assertIsNone(saved_later_booking.confirmation_token)
            self.assertEqual((saved_release.booking_id, saved_release.released_by_id), (booking.pk, staff.pk))
            self.assertEqual(saved_release.reason, "Original audit")
        finally:
            MigrationExecutor(connection).migrate(latest)
