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

from .availability import AVAILABLE, CLAIMABLE, search_slots
from .forms import RoomForm, RoomSearchForm, ScheduleDateForm, SlotCreateForm
from .models import Room, Slot


@never_cache
@login_required
@require_safe
def room_search(request):
    if not is_student(request.user):
        raise PermissionDenied

    form = RoomSearchForm(
        request.GET or None,
        initial={"date": localdate(), "min_capacity": 1},
    )
    slots = search_slots(**form.cleaned_data, student=request.user) if form.is_valid() else None

    return render(request, "rooms/search.html", {
        "form": form, "slots": slots, "available_status": AVAILABLE, "claimable_status": CLAIMABLE,
    })


def staff_slot_eligibility():
    active_booking = Booking.objects.active().filter(slot_id=OuterRef("pk"))
    return Q(starts_at__gt=Now()) & ~Exists(active_booking)


@never_cache
@role_required(STAFF)
@require_safe
def staff_schedule(request):
    form = ScheduleDateForm(request.GET or {"date": localdate()})
    slots = None
    if form.is_valid():
        scheduled_bookings = Booking.objects.exclude(status=Booking.Status.CANCELLED).annotate(
            can_release=release_eligibility(Now()),
        )
        slots = search_slots(form.cleaned_data["date"], min_capacity=1).annotate(
            can_manage=staff_slot_eligibility(),
        ).prefetch_related(
            Prefetch("bookings", queryset=scheduled_bookings, to_attr="scheduled_bookings"),
        )
    return render(request, "rooms/staff_schedule.html", {
        "form": form, "rooms": Room.objects.order_by("name", "pk"), "slots": slots,
    })


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def staff_room_form(request, room_id=None):
    room = get_object_or_404(Room, pk=room_id) if room_id is not None else None
    form = RoomForm(request.POST if request.method == "POST" else None, instance=room)
    if form.is_valid():
        form.save()
        messages.success(request, "Room added." if room is None else "Room updated.")
        return redirect("rooms:staff-schedule")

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
                return redirect(reverse("rooms:staff-schedule", query={"date": localdate(slot.starts_at)}))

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

    slot = get_object_or_404(Slot, pk=slot_id)
    # Recheck both eligibility rules in the SQLite write statement.
    updated = Slot.objects.filter(staff_slot_eligibility(), pk=slot.pk).update(
        is_blocked=action == "block",
    )
    if updated:
        messages.success(request, "Slot blocked." if action == "block" else "Slot reopened.")
    else:
        messages.error(request, "Only future slots without an active booking can be blocked or reopened.")
    return redirect(reverse("rooms:staff-schedule", query={"date": localdate(slot.starts_at)}))
