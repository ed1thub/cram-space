from datetime import datetime, time

from django.db.models import Case, CharField, Count, Exists, F, OuterRef, Q, Value, When
from django.utils.timezone import now

from bookings.models import CHECK_IN_WINDOW, Booking, ReleaseEvent

from .library_policy import ROOM_CAPACITIES, is_library_slot, library_codes, library_day_bounds, library_timezone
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


def library_slots(date, campus):
    opening, closing = library_day_bounds(date, campus)
    return Slot.objects.filter(
        room__library_code__in=library_codes(campus),
        starts_at__gte=opening,
        ends_at__lte=closing,
    ).select_related("room").order_by("room__library_code", "starts_at")


def slots_for_party(slots, campus, party_size):
    slots = slots.filter(room__capacity__gte=party_size)
    max_rooms = library_codes(campus, "max")
    if party_size >= 5:
        return slots.filter(room__library_code__in=max_rooms)

    squads = library_codes(campus, "squad")
    if party_size >= 3:
        return slots.filter(room__library_code__in=(*squads, *max_rooms))

    pods = library_codes(campus, "pod")
    booked_pods = Booking.objects.active().filter(
        slot__room__library_code__in=pods,
        slot__starts_at=OuterRef("starts_at"),
        slot__is_blocked=False,
    ).order_by().values("slot__starts_at").annotate(
        count=Count("slot__room", distinct=True),
    ).filter(count=len(pods))
    return slots.filter(
        Q(room__library_code__in=pods) | (Q(room__library_code__in=squads) & Exists(booked_pods)),
    )


def allows_party(slot, party_size):
    return is_library_slot(slot) and slots_for_party(
        Slot.objects.filter(pk=slot.pk), slot.room.library_campus, party_size,
    ).exists()


def search_slots(date, party_size, *, campus="M", student=None, start_hour=None, at=None):
    slots = slots_for_party(library_slots(date, campus), campus, party_size)
    if start_hour is not None:
        start = datetime.combine(date, time(start_hour), tzinfo=library_timezone(campus))
        slots = slots.filter(starts_at=start)
    return with_availability(slots, student=student, at=at)


def summarize_availability(slots, campus):
    """Return room-type counts for each slot without exposing room identities."""
    zone = library_timezone(campus)
    groups = {}
    for slot in slots:
        category = slot.room.library_type
        starts_at = slot.starts_at.astimezone(zone)
        key = (starts_at, category)
        if key not in groups:
            groups[key] = {
                "starts_at": starts_at,
                "ends_at": slot.ends_at.astimezone(zone),
                "room_type": category,
                "capacity": ROOM_CAPACITIES[category],
                "counts": dict.fromkeys((AVAILABLE, CLAIMABLE, "Blocked", "Taken", "Unavailable"), 0),
            }
        groups[key]["counts"][slot.availability] += 1

    result = sorted(groups.values(), key=lambda row: (row["starts_at"], row["capacity"]))
    for row in result:
        row["reserve_count"] = row["counts"][AVAILABLE]
        row["claim_count"] = row["counts"][CLAIMABLE]
        row["eligible_actions"] = [action for action, count in (
            ("reserve", row["reserve_count"]), ("claim", row["claim_count"]),
        ) if count]
    return result
