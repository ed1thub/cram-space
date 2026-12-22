from datetime import timedelta
from uuid import uuid4

from django.contrib import messages
from django.db import IntegrityError, OperationalError, transaction
from django.db.models.functions import Now
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.timezone import localdate, now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.roles import STAFF, STUDENT, role_required
from circulation.models import CirculationEvent
from circulation.policy import session_window
from circulation.services import ACTIVE_HOLDS, close_session_holds
from rooms.availability import AVAILABLE, CLAIMABLE, search_slots
from rooms.forms import PartySizeForm
from rooms.library_policy import CAMPUS_NAMES, is_library_slot, library_codes, library_day_bounds, library_timezone
from rooms.models import Slot

from .forms import ReleaseBookingForm, RoomTypeBookingForm
from .models import CHECK_IN_WINDOW, Booking, ReleaseEvent, release_eligibility


def prepare_booking(booking, current_time):
    reserved = booking.status == Booking.Status.RESERVED
    deadline = booking.slot.starts_at + CHECK_IN_WINDOW
    library_booking = is_library_slot(booking.slot)
    booking.can_cancel = reserved and current_time < booking.slot.starts_at
    booking.check_in_deadline = deadline if reserved and library_booking else None
    booking.can_check_in = (
        reserved and library_booking and booking.slot.starts_at <= current_time < deadline
    )
    booking.next_status_refresh_at = None
    if reserved and library_booking:
        booking.next_status_refresh_at = next((instant for instant in (
            booking.slot.starts_at, deadline, booking.slot.ends_at,
        ) if instant > current_time), None)
    booking.presentation_state = booking.status
    booking.presentation_label = booking.get_status_display()
    if reserved and library_booking and current_time >= deadline:
        ended = current_time >= booking.slot.ends_at
        booking.presentation_state = "missed" if ended else "overdue"
        booking.presentation_label = "Missed check-in" if ended else "Overdue"
    elif booking.status == Booking.Status.CHECKED_IN and current_time >= booking.slot.ends_at:
        booking.presentation_state = "completed"
        booking.presentation_label = "Completed"


@never_cache
@role_required(STUDENT)
@require_safe
def booking_history(request):
    current_time = now()
    bookings = list(Booking.objects.for_student(request.user).select_related("slot__room"))
    active_bookings = []
    past_bookings = []
    for booking in bookings:
        prepare_booking(booking, current_time)
        active = booking.status in (Booking.Status.RESERVED, Booking.Status.CHECKED_IN)
        if active and current_time < booking.slot.ends_at:
            active_bookings.append(booking)
        else:
            past_bookings.append(booking)
    active_bookings.sort(key=lambda booking: booking.slot.starts_at)
    return render(request, "bookings/history.html", {
        "bookings": bookings,
        "active_bookings": active_bookings,
        "past_bookings": past_bookings,
        "server_now": current_time,
    })


@never_cache
@role_required(STUDENT)
@require_safe
def booking_detail(request, booking_id):
    return render_booking(request, booking_id)


@never_cache
@role_required(STUDENT)
@require_http_methods(["GET", "HEAD", "POST"])
def confirm_type_booking(request):
    form = RoomTypeBookingForm(request.POST if request.method == "POST" else request.GET)
    form.fields["confirmation_token"].required = request.method == "POST"
    if not form.is_valid():
        return render_type_unavailable(request, form.cleaned_data, form=form, status=400)
    criteria = form.cleaned_data
    confirmation_token = criteria.pop("confirmation_token")
    if request.method == "POST":
        return assign_room(request, criteria, confirmation_token=confirmation_token)
    claim_time = now() if criteria["action"] == "claim" else None
    if not eligible_type_slots(criteria, request.user, claim_time=claim_time).exists():
        return render_type_unavailable(request, criteria)
    opens, _ = library_day_bounds(criteria["date"], criteria["campus"])
    starts_at = opens.replace(hour=criteria["start_hour"])
    return render(request, "bookings/confirm_type.html", {
        "form": form,
        "booking_request": {**criteria, "campus_name": CAMPUS_NAMES[criteria["campus"]] + " Library"},
        "starts_at": starts_at,
        "ends_at": starts_at + timedelta(hours=1),
        "claim_time": claim_time,
        "confirmation_token": uuid4(),
    })


def eligible_type_slots(criteria, student, *, claim_time=None):
    claim = criteria["action"] == "claim"
    slots = search_slots(
        criteria["date"], criteria["party_size"], campus=criteria["campus"],
        student=student if claim else None, start_hour=criteria["start_hour"], at=claim_time,
    )
    return slots.filter(
        room__library_code__in=library_codes(criteria["campus"], criteria["room_type"]),
        availability=CLAIMABLE if claim else AVAILABLE,
    ).order_by("room__library_code", "pk")


def assign_room(request, criteria, *, include_hour=True, confirmation_token=None):
    claim = criteria["action"] == "claim"
    assigned = None
    try:
        # SQLite uses IMMEDIATE transactions, so the writer lock is acquired
        # before reading the candidates or evaluating the seven-Pod fallback.
        with transaction.atomic():
            if confirmation_token is not None:
                existing = Booking.objects.for_student(request.user).filter(
                    confirmation_token=confirmation_token,
                ).first()
                if existing is not None:
                    return redirect("bookings:detail", booking_id=existing.pk)
            claim_time = now() if claim else None
            slot = eligible_type_slots(criteria, request.user, claim_time=claim_time).first()
            if slot is not None:
                booking = Booking.objects.create(
                    student=request.user, slot=slot, party_size=criteria["party_size"],
                    status=Booking.Status.CHECKED_IN if claim else Booking.Status.RESERVED,
                    checked_in_at=claim_time,
                    confirmation_token=confirmation_token,
                )
                if booking.created_at < (slot.ends_at if claim else slot.starts_at):
                    assigned = booking
                else:
                    transaction.set_rollback(True)
    except IntegrityError:
        pass
    except OperationalError as exc:
        if "database is locked" not in str(exc).lower():
            raise
    else:
        if assigned is not None:
            messages.success(request, "Booking confirmed and checked in." if claim else "Booking confirmed.")
            return redirect("bookings:detail", booking_id=assigned.pk)
    return render_type_unavailable(request, criteria, include_hour=include_hour)


@never_cache
@role_required(STUDENT)
@require_POST
def reserve_slot(request, slot_id):
    return legacy_type_booking(request, slot_id, action="reserve")


@never_cache
@role_required(STUDENT)
@require_POST
def claim_slot(request, slot_id):
    return legacy_type_booking(request, slot_id, action="claim")


def legacy_type_booking(request, slot_id, *, action):
    # Old links describe a category/time only. They cannot select the physical
    # room: allocation goes through the same server-side policy as Time Finder.
    slot = get_object_or_404(Slot.objects.select_related("room"), pk=slot_id)
    campus = slot.room.library_campus or "M"
    local_start = slot.starts_at.astimezone(library_timezone(campus))
    criteria = {
        "campus": campus, "date": local_start.date(), "start_hour": local_start.hour,
        "room_type": slot.room.library_type, "action": action,
    }
    form = PartySizeForm(request.POST)
    if not form.is_valid():
        return render_type_unavailable(request, criteria, include_hour=False, form=form, status=400)
    criteria["party_size"] = form.cleaned_data["party_size"]
    if not is_library_slot(slot):
        return render_type_unavailable(request, criteria, include_hour=False)
    return assign_room(request, criteria, include_hour=False)


def render_type_unavailable(request, criteria, *, include_hour=True, form=None, status=409):
    campus = criteria.get("campus", "M")
    filters = {
        "date": criteria.get("date") or localdate(timezone=library_timezone(campus)),
        "campus": campus,
        "party_size": criteria.get("party_size", 1),
    }
    if include_hour and criteria.get("start_hour") is not None:
        filters["start_hour"] = criteria["start_hour"]
    search_url = reverse("rooms:search", query=filters)
    return render(request, "bookings/reservation_unavailable.html", {
        "search_url": search_url, "claim": criteria.get("action") == "claim",
        "input_error": status == 400, "form": form,
    }, status=status)


@never_cache
@role_required(STUDENT)
@require_POST
def cancel_booking(request, booking_id):
    try:
        with transaction.atomic():
            cancelled = Booking.objects.for_student(request.user).filter(
                pk=booking_id,
                status=Booking.Status.RESERVED,
                slot__starts_at__gt=Now(),
            ).update(status=Booking.Status.CANCELLED, cancelled_at=Now())
            if cancelled:
                booking = Booking.objects.get(pk=booking_id)
                close_session_holds(
                    booking_id, actor=request.user, at=booking.cancelled_at, reason="Room booking cancelled."
                )
                return redirect("bookings:detail", booking_id=booking_id)
    except IntegrityError:
        return render_booking(request, booking_id, error="Cancellation could not be saved. Please retry.")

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
        "category": booking.slot.room.library_type or "",
        "room": booking.slot.room.library_code or "",
    })
    return render(
        request, "bookings/staff_release.html",
        {
            "booking": booking,
            "form": form,
            "error": error,
            "schedule_url": schedule_url,
            "release_opens_at": booking.slot.starts_at + CHECK_IN_WINDOW,
            "linked_pickup_count": booking.book_holds.filter(status__in=ACTIVE_HOLDS).count(),
            "closed_pickup_count": CirculationEvent.objects.filter(
                hold__booking=booking, kind=CirculationEvent.Kind.ROOM_CLOSED
            ).count(),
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
            close_session_holds(
                booking.pk, actor=staff, at=event.released_at, reason="Room released for confirmed no-show."
            )
            return True
        transaction.set_rollback(True)
        return False


def render_booking(request, booking_id, *, error=None):
    bookings = Booking.objects.for_student(request.user).select_related("slot__room")
    booking = get_object_or_404(bookings, pk=booking_id)
    current_time = now()
    prepare_booking(booking, current_time)
    return render(
        request,
        "bookings/detail.html",
        {
            "booking": booking,
            "can_cancel": booking.can_cancel,
            "can_link_pickup": is_library_slot(booking.slot) and session_window(booking, current_time),
            "linked_pickup_count": booking.book_holds.filter(status__in=ACTIVE_HOLDS).count(),
            "can_check_in": booking.can_check_in,
            "server_now": current_time,
            "check_in_deadline": booking.check_in_deadline,
            "error": error,
        },
        status=409 if error else 200,
    )
