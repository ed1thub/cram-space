from django.db import IntegrityError, transaction
from django.db.models.functions import Now
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.timezone import localdate, now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.roles import STAFF, STUDENT, role_required
from rooms.availability import AVAILABLE, CLAIMABLE, allows_party, with_availability
from rooms.forms import PartySizeForm
from rooms.library_policy import is_library_slot, library_timezone
from rooms.models import Slot

from .forms import ReleaseBookingForm
from .models import CHECK_IN_WINDOW, Booking, ReleaseEvent, release_eligibility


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
    form = PartySizeForm(request.POST)
    if not form.is_valid():
        slot = get_object_or_404(Slot.objects.select_related("room"), pk=slot_id)
        return render_slot_unavailable(request, slot, status=400)
    party_size = form.cleaned_data["party_size"]
    with transaction.atomic():
        slots = with_availability(Slot.objects.select_related("room"))
        slot = get_object_or_404(slots, pk=slot_id)
        if slot.availability == AVAILABLE and allows_party(slot, party_size):
            booking = Booking.objects.create(student=request.user, slot=slot, party_size=party_size)
            if booking.created_at < slot.starts_at:
                return redirect("bookings:detail", booking_id=booking.pk)
            transaction.set_rollback(True)

    return render_slot_unavailable(request, slot, party_size=party_size)


@never_cache
@role_required(STUDENT)
@require_POST
def claim_slot(request, slot_id):
    form = PartySizeForm(request.POST)
    if not form.is_valid():
        slot = get_object_or_404(Slot.objects.select_related("room"), pk=slot_id)
        return render_slot_unavailable(request, slot, claim=True, status=400)
    party_size = form.cleaned_data["party_size"]
    with transaction.atomic():
        claim_time = now()
        slots = with_availability(
            Slot.objects.select_related("room"), student=request.user, at=claim_time,
        )
        slot = get_object_or_404(slots, pk=slot_id)
        if slot.availability == CLAIMABLE and allows_party(slot, party_size):
            booking = Booking.objects.create(
                student=request.user, slot=slot, party_size=party_size,
                status=Booking.Status.CHECKED_IN, checked_in_at=claim_time,
            )
            if booking.created_at < slot.ends_at:
                return redirect("bookings:detail", booking_id=booking.pk)
            transaction.set_rollback(True)

    return render_slot_unavailable(request, slot, claim=True, party_size=party_size)


def render_slot_unavailable(request, slot, *, claim=False, party_size=1, status=409):
    campus = slot.room.library_campus or "M"
    date = localdate(slot.starts_at, library_timezone(campus))
    search_url = reverse("rooms:search", query={"date": date, "campus": campus, "party_size": party_size})
    return render(request, "bookings/reservation_unavailable.html", {
        "slot": slot, "search_url": search_url, "claim": claim,
        "input_error": status == 400,
    }, status=status)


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

    return render_booking(
        request, booking_id, error="Only a reserved booking for a future slot can be cancelled.",
    )


@never_cache
@role_required(STUDENT)
@require_POST
def check_in_booking(request, booking_id):
    bookings = Booking.objects.for_student(request.user).select_related("slot__room")
    booking = get_object_or_404(bookings, pk=booking_id)
    if not is_library_slot(booking.slot):
        return render_booking(request, booking_id, error="This slot is outside the library booking schedule.")
    checked_in = Booking.objects.for_student(request.user).filter(
        pk=booking_id,
        status=Booking.Status.RESERVED,
        slot__starts_at__lte=Now(),
        slot__starts_at__gt=Now() - CHECK_IN_WINDOW,
    ).update(status=Booking.Status.CHECKED_IN, checked_in_at=Now())
    if checked_in:
        return redirect("bookings:detail", booking_id=booking_id)

    return render_booking(
        request,
        booking_id,
        error="Check-in could not be completed. Review the booking status below.",
    )


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def staff_release_booking(request, booking_id):
    bookings = Booking.objects.select_related("slot__room", "release_event__released_by").annotate(
        can_release=release_eligibility(Now()),
    )
    booking = get_object_or_404(bookings, pk=booking_id)
    form = ReleaseBookingForm(request.POST if request.method == "POST" else None)
    status = 200
    error = None
    if request.method == "POST":
        status = 400
        if form.is_valid():
            status = 409
            try:
                if record_no_show_release(booking, request.user, form.cleaned_data["reason"]):
                    return redirect("bookings:staff-release", booking_id=booking_id)
            except IntegrityError:
                error = "The release record could not be saved."
            else:
                error = "Release is available for Reserved bookings after the check-in window and before the slot ends."
            booking = get_object_or_404(bookings, pk=booking_id)
        else:
            for field in form:
                if field.errors:
                    field.field.widget.attrs["autofocus"] = True
                    break

    booking.can_release = booking.can_release and is_library_slot(booking.slot)
    campus = booking.slot.room.library_campus or "M"
    schedule_url = reverse("rooms:staff-schedule", query={
        "date": localdate(booking.slot.starts_at, library_timezone(campus)), "campus": campus,
    })
    return render(
        request, "bookings/staff_release.html",
        {
            "booking": booking,
            "form": form,
            "error": error,
            "schedule_url": schedule_url,
            "release_opens_at": booking.slot.starts_at + CHECK_IN_WINDOW,
        },
        status=status,
    )


def record_no_show_release(booking, staff, reason):
    if not is_library_slot(booking.slot):
        return False
    with transaction.atomic():
        released = Booking.objects.filter(release_eligibility(Now()), pk=booking.pk).update(
            status=Booking.Status.RELEASED,
        )
        if not released:
            return False
        event = ReleaseEvent.objects.create(booking=booking, released_by=staff, reason=reason)
        if booking.slot.starts_at + CHECK_IN_WINDOW <= event.released_at < booking.slot.ends_at:
            return True
        transaction.set_rollback(True)
        return False


def render_booking(request, booking_id, *, error=None):
    bookings = Booking.objects.for_student(request.user).select_related("slot__room")
    booking = get_object_or_404(bookings, pk=booking_id)
    current_time = now()
    starts_at = booking.slot.starts_at
    reserved = booking.status == Booking.Status.RESERVED
    check_in_deadline = starts_at + CHECK_IN_WINDOW
    library_booking = is_library_slot(booking.slot)
    return render(
        request,
        "bookings/detail.html",
        {
            "booking": booking,
            "can_cancel": reserved and current_time < starts_at,
            "can_check_in": reserved and starts_at <= current_time < check_in_deadline and library_booking,
            "server_now": current_time,
            "check_in_deadline": check_in_deadline if reserved and library_booking else None,
            "error": error,
        },
        status=409 if error else 200,
    )
