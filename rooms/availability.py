from django.db.models import Case, CharField, Exists, F, OuterRef, Q, Value, When
from django.utils.timezone import now

from bookings.models import CHECK_IN_WINDOW, Booking, ReleaseEvent

from .models import Slot


AVAILABLE = "Available"
CLAIMABLE = "Available to claim"


def with_availability(slots, *, student=None, at=None):
    at = now() if at is None else at
    active_bookings = Booking.objects.active().filter(slot_id=OuterRef("pk"))
    states = [
        When(is_blocked=True, then=Value("Blocked")),
        When(Exists(active_bookings), then=Value("Taken")),
    ]
    if student is not None:
        releases = ReleaseEvent.objects.filter(
            booking__slot_id=OuterRef("pk"),
            booking__status=Booking.Status.RELEASED,
            released_at__gte=F("booking__slot__starts_at") + CHECK_IN_WINDOW,
            released_at__lte=at,
        )
        states.append(When(
            Q(ends_at__gt=at) & Exists(releases)
            & ~Exists(releases.filter(booking__student_id=student.pk)),
            then=Value(CLAIMABLE),
        ))
    return slots.annotate(
        availability=Case(
            *states,
            When(starts_at__lte=at, then=Value("Unavailable")),
            default=Value(AVAILABLE),
            output_field=CharField(),
        )
    )


def search_slots(date, min_capacity, *, student=None):
    slots = Slot.objects.filter(starts_at__date=date, room__capacity__gte=min_capacity)
    return with_availability(slots, student=student).select_related("room").order_by(
        "room__name", "room_id", "starts_at",
    )
