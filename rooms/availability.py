from django.db.models import Case, CharField, Exists, OuterRef, Value, When
from django.utils.timezone import now

from bookings.models import Booking

from .models import Slot


AVAILABLE = "Available"


def search_slots(date, min_capacity):
    active_bookings = Booking.objects.filter(
        slot_id=OuterRef("pk"),
        status__in=[Booking.Status.RESERVED, Booking.Status.CHECKED_IN],
    )
    return (
        Slot.objects.filter(starts_at__date=date, room__capacity__gte=min_capacity)
        .select_related("room")
        .annotate(
            availability=Case(
                When(is_blocked=True, then=Value("Blocked")),
                When(Exists(active_bookings), then=Value("Taken")),
                When(starts_at__lte=now(), then=Value("Unavailable")),
                default=Value(AVAILABLE),
                output_field=CharField(),
            )
        )
        .order_by("room__name", "room_id", "starts_at")
    )
