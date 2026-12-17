from datetime import UTC, datetime, time, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from rooms.library_policy import (
    CAMPUS_NAMES,
    CLOSING_HOUR,
    FIRST_SLOT_HOUR,
    library_codes,
    library_day_bounds,
    library_room_capacity,
    library_timezone,
)
from rooms.models import Room, Slot


class Command(BaseCommand):
    help = "Create the fictional Melbourne and Sydney library rooms and future hourly slots."

    @transaction.atomic
    def handle(self, *args, **options):
        rooms_created = 0
        slots_created = 0
        slots_skipped = 0
        for campus, name in CAMPUS_NAMES.items():
            zone = library_timezone(campus)
            tomorrow = timezone.localdate(timezone=zone) + timedelta(days=1)
            first_start, _ = library_day_bounds(tomorrow, campus)
            _, last_close = library_day_bounds(tomorrow + timedelta(days=6), campus)
            for code in library_codes(campus):
                capacity = library_room_capacity(code)
                room, created = Room.objects.get_or_create(
                    library_code=code,
                    defaults={"name": code, "location": f"{name} Library", "capacity": capacity},
                )
                if room.capacity != capacity:
                    raise CommandError(f"{code} must have a capacity of {capacity}.")
                rooms_created += int(created)

                existing_starts = set(room.slots.filter(
                    starts_at__gte=first_start, starts_at__lt=last_close,
                ).values_list("starts_at", flat=True))
                new_slots = []
                for day in range(7):
                    slot_date = tomorrow + timedelta(days=day)
                    for hour in range(FIRST_SLOT_HOUR, CLOSING_HOUR):
                        starts_at = datetime.combine(slot_date, time(hour), tzinfo=zone).astimezone(UTC)
                        if starts_at in existing_starts:
                            slots_skipped += 1
                            continue
                        new_slots.append(Slot(
                            room=room,
                            starts_at=starts_at,
                            ends_at=starts_at + timedelta(hours=1),
                        ))
                Slot.objects.bulk_create(new_slots)
                slots_created += len(new_slots)

        self.stdout.write(self.style.SUCCESS("Fictional library setup completed."))
        self.stdout.write(f"Rooms created: {rooms_created}")
        self.stdout.write(f"Slots created: {slots_created}")
        self.stdout.write(f"Existing slots skipped: {slots_skipped}")
