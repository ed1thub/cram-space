from django.db.models.functions import Now
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from accounts.roles import STUDENT, role_required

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
