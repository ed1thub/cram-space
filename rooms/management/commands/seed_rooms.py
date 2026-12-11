from datetime import datetime, time, timedelta

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from rooms.models import Room, Slot


class Command(BaseCommand):

    help = "Create fictional study rooms and future hourly slots."

    @transaction.atomic
    def handle(self, *args, **options):

        sample_rooms = [
            ("Study Room A", "Library - Level 1", 4),
            ("Study Room B", "Library - Level 1", 6),
            ("Study Room C", "Library - Level 2", 8),
            ("Collaboration Room", "Building B - Level 1", 12),
            ("Quiet Study Room", "Building C - Level 2", 2),
        ]

        rooms_created = 0
        slots_created = 0
        slots_skipped = 0

        tomorrow = timezone.localdate() + timedelta(days=1)

        for name, location, capacity in sample_rooms:

            room = Room.objects.filter(name=name, location=location).order_by("pk").first()
            if room is None:
                room = Room.objects.create(name=name, location=location, capacity=capacity)
                rooms_created += 1

                self.stdout.write(
                    self.style.SUCCESS(f"Created room: {name}")
                )

            else:
                self.stdout.write(f"Existing room retained: {name}")

            for day in range(7):

                slot_date = tomorrow + timedelta(days=day)

                for hour in range(9, 17):

                    starts_at = timezone.make_aware(
                        datetime.combine(slot_date, time(hour))
                    )

                    ends_at = starts_at + timedelta(minutes=60)

                    if Slot.objects.filter(
                        room=room,
                        starts_at=starts_at,
                    ).exists():
                        slots_skipped += 1
                        continue

                    slot = Slot(
                        room=room,
                        starts_at=starts_at,
                        ends_at=ends_at,
                        is_blocked=False,
                    )

                    try:
                        slot.full_clean()

                    except ValidationError as error:
                        raise CommandError(
                            f"Invalid sample slot for {name}: {error}"
                        ) from error

                    slot.save()
                    slots_created += 1

        self.stdout.write(
            self.style.SUCCESS("Sample room setup completed.")
        )

        self.stdout.write(f"Rooms created: {rooms_created}")
        self.stdout.write(f"Slots created: {slots_created}")
        self.stdout.write(f"Existing slots skipped: {slots_skipped}")
