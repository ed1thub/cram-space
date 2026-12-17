from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Prefetch, Q
from django.db.models.functions import Now
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.timezone import localdate
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.roles import STAFF, is_student, role_required
from bookings.models import Booking, release_eligibility

from .availability import AVAILABLE, CLAIMABLE, library_slots, search_slots, with_availability
from .forms import CampusScheduleForm, RoomForm, RoomSearchForm, SlotCreateForm
from .library_policy import is_library_slot, library_codes, library_timezone
from .models import Room, Slot


@never_cache
@login_required
@require_safe
def room_search(request):
    if not is_student(request.user):
        raise PermissionDenied

    form = RoomSearchForm(
        request.GET or None,
        initial={"date": localdate(), "party_size": 1},
    )
    slots = search_slots(**form.cleaned_data, student=request.user) if form.is_valid() else None

    return render(request, "rooms/search.html", {
        "form": form, "slots": slots, "available_status": AVAILABLE, "claimable_status": CLAIMABLE,
    })


def staff_slot_schedule_url(slot):
    campus = slot.room.library_campus or "M"
    return reverse("rooms:staff-schedule", query={
        "date": localdate(slot.starts_at, library_timezone(campus)), "campus": campus,
    })


def staff_slot_eligibility():
    active_booking = Booking.objects.active().filter(slot_id=OuterRef("pk"))
    return Q(starts_at__gt=Now()) & ~Exists(active_booking)


@never_cache
@role_required(STAFF)
@require_safe
def staff_schedule(request):
    form = CampusScheduleForm(request.GET or {"date": localdate()})
    campus = "M"
    slots = None
    if form.is_valid():
        campus = form.cleaned_data["campus"]
        scheduled_bookings = Booking.objects.exclude(status=Booking.Status.CANCELLED).annotate(
            can_release=release_eligibility(Now()),
        )
        slots = with_availability(library_slots(form.cleaned_data["date"], campus)).annotate(
            can_manage=staff_slot_eligibility(),
        ).prefetch_related(
            Prefetch("bookings", queryset=scheduled_bookings, to_attr="scheduled_bookings"),
        )
    return render(request, "rooms/staff_schedule.html", {
        "form": form, "rooms": Room.objects.filter(library_code__in=library_codes(campus)).order_by("library_code"),
        "slots": slots,
    })


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def staff_room_form(request, room_id=None):
    room = get_object_or_404(Room, pk=room_id) if room_id is not None else None
    form = RoomForm(request.POST if request.method == "POST" else None, instance=room)
    if form.is_valid():
        saved = form.save()
        messages.success(request, "Room added." if room is None else "Room updated.")
        campus = saved.library_campus or "M"
        return redirect(reverse("rooms:staff-schedule", query={
            "date": localdate(timezone=library_timezone(campus)), "campus": campus,
        }))

    return render(request, "rooms/staff_form.html", {
        "form": form, "title": "Add room" if room is None else "Edit room", "submit": "Save room",
    })


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def staff_slot_create(request):
    form = SlotCreateForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            with transaction.atomic():
                if form.cleaned_data["starts_at"] <= timezone.now():
                    form.add_error("starts_at", "Choose a start time in the future.")
                else:
                    slot = form.save()
        except IntegrityError:
            form.add_error(None, "Could not add the slot. Check for an existing slot at that time.")
        else:
            if not form.errors:
                messages.success(request, "Slot added.")
                return redirect(staff_slot_schedule_url(slot))

    return render(request, "rooms/staff_form.html", {
        "form": form, "title": "Add slot", "submit": "Add slot",
    })


@never_cache
@role_required(STAFF)
@require_POST
def staff_slot_status(request, slot_id):
    action = request.POST.get("action")
    if action not in ("block", "reopen"):
        return HttpResponseBadRequest("Choose Block or Reopen.")

    slot = get_object_or_404(Slot.objects.select_related("room"), pk=slot_id)
    updated = 0
    if is_library_slot(slot):
        # Recheck both eligibility rules in the SQLite write statement.
        updated = Slot.objects.filter(staff_slot_eligibility(), pk=slot.pk).update(
            is_blocked=action == "block",
        )
    if updated:
        messages.success(request, "Slot blocked." if action == "block" else "Slot reopened.")
    else:
        messages.error(request, "Only future slots without an active booking can be blocked or reopened.")
    return redirect(staff_slot_schedule_url(slot))
