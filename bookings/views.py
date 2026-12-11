from django.db import transaction
from django.db.models.functions import Now
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.timezone import localdate, now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from accounts.roles import STUDENT, role_required
from rooms.availability import AVAILABLE, with_availability
from rooms.models import Slot

from .models import Booking


@never_cache
@role_required(STUDENT)
@require_safe
def booking_history(request):
    bookings = Booking.objects.for_student(request.user).select_related("slot__room")
    return render(request, "bookings/history.html", {"bookings": bookings})


@never_cache
@role_required(STUDENT)
@require_safe
def booking_detail(request, booking_id):
    return render_booking(request, booking_id)


@never_cache
@role_required(STUDENT)
@require_POST
def reserve_slot(request, slot_id):
    with transaction.atomic():
        slots = with_availability(Slot.objects.select_related("room"))
        slot = get_object_or_404(slots, pk=slot_id)
        if slot.availability == AVAILABLE:
            booking = Booking.objects.create(student=request.user, slot=slot)
            if booking.created_at < slot.starts_at:
                return redirect("bookings:detail", booking_id=booking.pk)
            transaction.set_rollback(True)

    search_url = reverse("rooms:search", query={"date": localdate(slot.starts_at), "min_capacity": 1})
    return render(request, "bookings/reservation_unavailable.html", {
        "slot": slot, "search_url": search_url,
    }, status=409)


@never_cache
@role_required(STUDENT)
@require_POST
def cancel_booking(request, booking_id):
    cancelled = Booking.objects.for_student(request.user).filter(
        pk=booking_id,
        status=Booking.Status.RESERVED,
        slot__starts_at__gt=Now(),
    ).update(status=Booking.Status.CANCELLED, cancelled_at=Now())
    if cancelled:
        return redirect("bookings:detail", booking_id=booking_id)

    return render_booking(request, booking_id, status=409)


def render_booking(request, booking_id, *, status=200):
    bookings = Booking.objects.for_student(request.user).select_related("slot__room")
    booking = get_object_or_404(bookings, pk=booking_id)
    can_cancel = (
        booking.status == Booking.Status.RESERVED and booking.slot.starts_at > now()
    )
    return render(
        request,
        "bookings/detail.html",
        {"booking": booking, "can_cancel": can_cancel, "cancel_failed": status == 409},
        status=status,
    )
