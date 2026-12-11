from django.db.models import Case, CharField, Exists, OuterRef, Value, When
from django.utils.timezone import now

from bookings.models import Booking

from .models import Slot


AVAILABLE = "Available"


def with_availability(slots):
    active_bookings = Booking.objects.active().filter(slot_id=OuterRef("pk"))
    return slots.annotate(
        availability=Case(
            When(is_blocked=True, then=Value("Blocked")),
            When(Exists(active_bookings), then=Value("Taken")),
            When(starts_at__lte=now(), then=Value("Unavailable")),
            default=Value(AVAILABLE),
            output_field=CharField(),
        )
    )


def search_slots(date, min_capacity):
    slots = Slot.objects.filter(starts_at__date=date, room__capacity__gte=min_capacity)
    return with_availability(slots).select_related("room").order_by(
        "room__name", "room_id", "starts_at",
    )
