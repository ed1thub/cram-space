from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import models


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

     if self.starts_at and self.ends_at:
            if self.ends_at - self.starts_at != timedelta(minutes=60):
                raise ValidationError({
                    "ends_at": "Each slot must last exactly 60 minutes."
                })

            if self.room_id:
                overlapping_slots = Slot.objects.filter(
                    room_id=self.room_id,
                    starts_at__lt=self.ends_at,
                    ends_at__gt=self.starts_at,
                ).exclude(pk=self.pk)

                if overlapping_slots.exists():
                    raise ValidationError(
                        "This slot overlaps with an existing slot."
                    )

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
        ]

    def __str__(self):
        return f"{self.room.name} - {self.starts_at}"