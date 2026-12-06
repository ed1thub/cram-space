from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Case, CharField, Exists, OuterRef, Value, When
from django.shortcuts import render
from django.utils.timezone import localdate, now
from django.views.decorators.http import require_safe

from bookings.models import Booking

from .forms import RoomSearchForm
from .models import Slot


@login_required
@require_safe
def room_search(request):
    if set(request.user.groups.values_list("name", flat=True)) != {"Student"}:
        raise PermissionDenied

    form = RoomSearchForm(
        request.GET or None,
        initial={"date": localdate(), "min_capacity": 1},
    )
    slots = None
    if form.is_valid():
        active_bookings = Booking.objects.filter(
            slot_id=OuterRef("pk"),
            status__in=[Booking.Status.RESERVED, Booking.Status.CHECKED_IN],
        )
        slots = (
            Slot.objects.filter(
                starts_at__date=form.cleaned_data["date"],
                room__capacity__gte=form.cleaned_data["min_capacity"],
            )
            .select_related("room")
            .annotate(
                availability=Case(
                    When(is_blocked=True, then=Value("Blocked")),
                    When(Exists(active_bookings), then=Value("Taken")),
                    When(starts_at__lte=now(), then=Value("Unavailable")),
                    default=Value("Available"),
                    output_field=CharField(),
                )
            )
            .order_by("room__name", "room_id", "starts_at")
        )

    return render(request, "rooms/search.html", {"form": form, "slots": slots})
