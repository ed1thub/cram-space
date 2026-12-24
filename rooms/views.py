from collections import Counter, defaultdict
from itertools import groupby

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Case, Exists, OuterRef, Prefetch, Q, Value, When
from django.db.models.functions import Now
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.timezone import localdate
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.roles import STAFF, is_student, role_required
from bookings.models import CHECK_IN_WINDOW, Booking, release_eligibility

from .availability import library_slots, search_slots, summarize_availability
from .forms import CampusScheduleForm, RoomForm, RoomSearchForm, SlotCreateForm
from .library_policy import CAMPUS_NAMES, ROOM_CAPACITIES, is_library_slot, library_codes, library_day_bounds, library_timezone
from .models import Room, Slot


def next_search_date():
    """Return the first day with an open slot that has not ended, or today when there is none."""
    slot = Slot.objects.filter(
        room__library_code__in=library_codes("M"), is_blocked=False, ends_at__gt=timezone.now(),
    ).order_by("starts_at").first()
    return localdate(slot and slot.starts_at)


def group_by_room_type(rows):
    """Order each room type's times, leaving out the ones that have already started."""
    offers = {}
    for row in rows:
        offer = offers.setdefault(row["room_type"], {"room_type": row["room_type"], "claims": [], "starts": []})
        if row["claim_count"]:
            offer["claims"].append(row)
        elif row["reserve_count"] or row["starts_at"] > timezone.now():
            offer["starts"].append(row)
    return [offer for offer in offers.values() if offer["claims"] or offer["starts"]]


@never_cache
@login_required
@require_safe
def room_search(request):
    if not is_student(request.user):
        raise PermissionDenied

    form = RoomSearchForm(
        request.GET or None,
        initial={"date": next_search_date(), "party_size": 1},
    )
    slots = search_slots(**form.cleaned_data, student=request.user) if form.is_valid() else None

    windows = []
    room_offers = []
    selected = None
    campus = form.cleaned_data["campus"] if slots is not None else "M"
    if slots is not None:
        rows = summarize_availability(slots, campus)
        offers = [row for row in rows if row["eligible_actions"]]
        room_offers = group_by_room_type(rows)
        if offers:
            action = offers[0]["eligible_actions"][0]
            selected = {"row": offers[0], "action": action, "count": offers[0][f"{action}_count"]}
        for starts_at, group in groupby(offers, key=lambda row: row["starts_at"]):
            categories = list(group)
            windows.append({
                "starts_at": starts_at, "ends_at": categories[0]["ends_at"],
                "categories": categories,
                "count": sum(row["reserve_count"] + row["claim_count"] for row in categories),
            })
    return render(request, "rooms/search.html", {
        "form": form, "slots": slots, "windows": windows, "room_offers": room_offers, "selected": selected,
        "campus_name": CAMPUS_NAMES[campus], "campus_timezone": library_timezone(campus),
    })


def staff_slot_schedule_url(slot):
    campus = slot.room.library_campus or "M"
    return room_schedule_url(slot.room, localdate(slot.starts_at, library_timezone(campus)))


def room_schedule_url(room, day):
    campus = room.library_campus or "M"
    filters = {"date": day, "campus": campus}
    if room.library_campus:
        filters.update(category=room.library_type, room=room.library_code)
    return reverse("rooms:staff-schedule", query=filters)


def requested_schedule_day(request, campus):
    form = CampusScheduleForm({"campus": campus, "date": request.GET.get("date")})
    return form.cleaned_data["date"] if form.is_valid() else None


def staff_slot_eligibility():
    active_booking = Booking.objects.active().filter(slot_id=OuterRef("pk"))
    return Q(starts_at__gt=Now()) & ~Exists(active_booking)


@never_cache
@role_required(STAFF)
@require_safe
def staff_schedule(request):
    data = request.GET.copy()
    campus = data.get("campus") or "M"
    if "date" not in data:
        data["date"] = localdate(timezone=library_timezone(campus if campus in CAMPUS_NAMES else "M"))
    form = CampusScheduleForm(data)
    context = {"form": form}
    if not form.is_valid():
        return render(request, "rooms/staff_schedule.html", context)

    campus = form.cleaned_data["campus"]
    day = form.cleaned_data["date"]
    zone = library_timezone(campus)
    category_names = tuple(ROOM_CAPACITIES)
    rooms = list(Room.objects.filter(library_code__in=library_codes(campus)).order_by("library_code"))
    category = request.GET.get("category")
    if category not in category_names:
        category = next((kind for kind in category_names if any(room.library_type == kind for room in rooms)), "pod")
    category_rooms = [room for room in rooms if room.library_type == category]
    selected_room = next(
        (room for room in category_rooms if room.library_code == request.GET.get("room")),
        category_rooms[0] if category_rooms else None,
    )

    clock = Now()
    scheduled_bookings = Booking.objects.order_by("created_at", "pk").annotate(
        can_release=release_eligibility(clock),
    )
    slots = list(library_slots(day, campus).annotate(
        can_manage=staff_slot_eligibility(),
        started=Case(When(starts_at__lte=clock, then=Value(True)), default=Value(False)),
        ended=Case(When(ends_at__lte=clock, then=Value(True)), default=Value(False)),
    ).prefetch_related(
        Prefetch("bookings", queryset=scheduled_bookings, to_attr="scheduled_bookings"),
    ))

    def schedule_url(kind, room=None):
        query = {"date": day, "campus": campus, "category": kind}
        if room is not None:
            query["room"] = room.library_code
        return reverse("rooms:staff-schedule", query=query)

    statuses = Counter()
    per_room = defaultdict(Counter)
    slots_by_room = defaultdict(list)
    overdue = []
    for slot in slots:
        active = next((booking for booking in slot.scheduled_bookings if booking.status in (
            Booking.Status.RESERVED, Booking.Status.CHECKED_IN,
        )), None)
        slot.current = slot.started and not slot.ended
        if active and active.can_release:
            overdue.append({
                "slot": slot, "deadline": slot.starts_at + CHECK_IN_WINDOW,
                "url": schedule_url(slot.room.library_type, slot.room) + f"#slot-{slot.pk}",
            })
        if slot.is_blocked:
            slot.schedule_status = "Blocked"
        elif active and active.status == Booking.Status.RESERVED:
            if slot.ended:
                slot.schedule_status = "Missed check-in"
            elif active.can_release:
                slot.schedule_status = "Overdue"
            else:
                slot.schedule_status = "Reserved"
        elif active:
            slot.schedule_status = "Completed" if slot.ended else "Checked in"
        elif slot.current and any(booking.status == Booking.Status.RELEASED for booking in slot.scheduled_bookings):
            slot.schedule_status = "Released"
        else:
            slot.schedule_status = "Unavailable" if slot.started else "Available"
        statuses[slot.schedule_status] += 1
        per_room[slot.room_id][slot.schedule_status] += 1
        slots_by_room[slot.room_id].append(slot)

    categories = [
        {
            "name": kind, "count": sum(room.library_type == kind for room in rooms),
            "overdue": sum(per_room[room.pk]["Overdue"] for room in rooms if room.library_type == kind),
            "url": schedule_url(kind),
        }
        for kind in category_names
    ]
    room_choices = [
        {
            "room": room, "url": schedule_url(category, room),
            "overdue": per_room[room.pk]["Overdue"], "reserved": per_room[room.pk]["Reserved"],
        }
        for room in category_rooms
    ]
    context.update({
        "schedule_valid": True, "campus": campus, "campus_name": CAMPUS_NAMES[campus], "timezone_name": zone.key,
        "day": day, "category": category, "categories": categories, "room_choices": room_choices,
        "rooms": rooms, "selected_room": selected_room,
        "slots": slots_by_room[selected_room.pk] if selected_room else [],
        "overdue": overdue, "reserved_count": statuses["Reserved"],
        "checked_in_count": sum(slot.current and slot.schedule_status == "Checked in" for slot in slots),
        "blocked_count": statuses["Blocked"], "overdue_count": len(overdue),
        "server_now": timezone.now(),

    })
    return render(request, "rooms/staff_schedule.html", context)


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def staff_room_form(request, room_id=None):
    room = get_object_or_404(Room, pk=room_id) if room_id is not None else None
    campus = (room.library_campus if room else request.GET.get("campus")) or "M"
    day = requested_schedule_day(request, campus)
    form = RoomForm(request.POST if request.method == "POST" else None, instance=room)
    if form.is_valid():
        try:
            with transaction.atomic():
                saved = form.save()
        except IntegrityError:
            if room is not None or not Room.objects.filter(library_code=form.cleaned_data["library_code"]).exists():
                raise
            form.add_error("library_code", "This library room code is already registered.")
        else:
            messages.success(request, "Room added." if room is None else "Room updated.")
            if day is not None:
                return redirect(room_schedule_url(saved, day))
            campus = saved.library_campus or "M"
            return redirect(reverse("rooms:staff-schedule", query={
                "date": localdate(timezone=library_timezone(campus)), "campus": campus,
            }))

    return render(request, "rooms/staff_form.html", {
        "form": form, "title": "Add room" if room is None else "Edit room", "submit": "Save room",
        "back_url": room_schedule_url(room, day) if room and day else reverse(
            "rooms:staff-schedule", query={"date": day, "campus": campus} if day else None,
        ),
    })


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def staff_slot_create(request):
    selected_room = None
    initial = {}
    if request.GET.get("room"):
        selected_room = Room.objects.filter(library_code=request.GET["room"]).first()
        if selected_room and not selected_room.library_campus:
            selected_room = None
    day = requested_schedule_day(request, selected_room.library_campus) if selected_room else None
    if selected_room:
        initial["room"] = selected_room.pk
        if day:
            first_start, _ = library_day_bounds(day, selected_room.library_campus)
            if first_start > timezone.now() and not Slot.objects.filter(room=selected_room, starts_at=first_start).exists():
                initial["starts_at"] = first_start.strftime("%Y-%m-%dT%H:%M")
    form = SlotCreateForm(request.POST if request.method == "POST" else None, initial=initial)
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
        "back_url": room_schedule_url(selected_room, day) if selected_room and day else reverse("rooms:staff-schedule"),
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
