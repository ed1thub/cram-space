from datetime import timedelta

from django.conf import settings
from django.db import models

from rooms.models import Slot


CHECK_IN_WINDOW = timedelta(minutes=15)
MAX_UPCOMING_BOOKINGS = 3


def release_eligibility(at):
    return models.Q(
        status=Booking.Status.RESERVED,
        slot__starts_at__lte=at - CHECK_IN_WINDOW,
        slot__ends_at__gt=at,
    )


class BookingQuerySet(models.QuerySet):
    def for_student(self, user):
        return self.filter(student_id=user.pk)

    def active(self):
        return self.filter(status__in=(Booking.Status.RESERVED, Booking.Status.CHECKED_IN))


class Booking(models.Model):
    objects = BookingQuerySet.as_manager()

    class Status(models.TextChoices):
        RESERVED = "reserved", "Reserved"
        CHECKED_IN = "checked_in", "Checked In"
        CANCELLED = "cancelled", "Cancelled"
        RELEASED = "released", "Released"

    slot = models.ForeignKey(
        Slot,
        on_delete=models.PROTECT,
        related_name="bookings",
    )

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bookings",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.RESERVED,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    party_size = models.PositiveSmallIntegerField(null=True, blank=True)
    confirmation_token = models.UUIDField(null=True, blank=True, editable=False)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["student", "confirmation_token"],
                name="unique_student_confirmation_token",
            ),
            models.CheckConstraint(
                condition=models.Q(party_size__isnull=True) | models.Q(party_size__gte=1, party_size__lte=6),
                name="booking_party_size_between_1_and_6",
            ),
            models.UniqueConstraint(
                fields=["slot"],
                condition=models.Q(
                    status__in=["reserved", "checked_in"]
                ),
                name="unique_active_booking_per_slot",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        "reserved",
                        "checked_in",
                        "cancelled",
                        "released",
                    ]
                ),
                name="valid_booking_status",
            ),
        ]

    def __str__(self):
        return f"{self.student.username} - {self.slot} - {self.status}"

class ReleaseEvent(models.Model):
    booking = models.OneToOneField(
        Booking,
        on_delete=models.PROTECT,
        related_name="release_event",
    )

    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="release_events",
    )

    released_at = models.DateTimeField(auto_now_add=True)
    reason = models.TextField()

    class Meta:
        ordering = ["-released_at"]

    def __str__(self):
        return f"Release event for booking {self.booking_id}"
