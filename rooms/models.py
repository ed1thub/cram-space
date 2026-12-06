from datetime import UTC, timedelta

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import TruncHour
from django.utils import timezone


class TruncUtcHour(TruncHour):
    def __init__(self, expression):
        super().__init__(expression, tzinfo=UTC)


class Room(models.Model):
    name = models.CharField(max_length=100)
    location = models.CharField(max_length=150)
    capacity = models.PositiveIntegerField()

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(capacity__gt=0),
                name="room_capacity_gt_zero",
            ),
        ]

    def __str__(self):
        return self.name


class Slot(models.Model):

    room = models.ForeignKey(
        Room,
        on_delete=models.PROTECT,
        related_name="slots",
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    is_blocked = models.BooleanField(default=False)

    def clean(self):
        super().clean()
        if not self.starts_at or not self.ends_at:
            return

        if timezone.is_naive(self.starts_at) or timezone.is_naive(self.ends_at):
            raise ValidationError("Slot times must include a time zone.")

        start = self.starts_at.astimezone(UTC)
        end = self.ends_at.astimezone(UTC)
        if start != start.replace(minute=0, second=0, microsecond=0):
            raise ValidationError({"starts_at": "Each slot must start on the hour."})
        if end - start != timedelta(hours=1):
            raise ValidationError({"ends_at": "Each slot must last exactly 60 minutes."})

        if self.room_id and Slot.objects.filter(
            room_id=self.room_id,
            starts_at__lt=self.ends_at,
            ends_at__gt=self.starts_at,
        ).exclude(pk=self.pk).exists():
            raise ValidationError("This slot overlaps with an existing slot.")

    class Meta:
        ordering = ["starts_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["room", "starts_at"],
                name="unique_room_slot_start",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    ends_at__gt=models.F("starts_at")
                ),
                name="slot_end_after_start",
            ),
            # Melbourne's modern offsets are whole hours, so its hourly slot grid
            # also lands on UTC hour boundaries, including daylight-saving changes.
            models.CheckConstraint(
                condition=models.Q(starts_at=TruncUtcHour("starts_at")),
                name="slot_start_on_hour",
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at=models.F("starts_at") + timedelta(hours=1)),
                name="slot_duration_one_hour",
            ),
        ]

    def __str__(self):
        return f"{self.room.name} - {self.starts_at}"
