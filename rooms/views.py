from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.utils.timezone import localdate
from django.views.decorators.http import require_safe

from accounts.roles import is_student

from .availability import search_slots
from .forms import RoomSearchForm


@login_required
@require_safe
def room_search(request):
    if not is_student(request.user):
        raise PermissionDenied

    form = RoomSearchForm(
        request.GET or None,
        initial={"date": localdate(), "min_capacity": 1},
    )
    slots = search_slots(**form.cleaned_data) if form.is_valid() else None

    return render(request, "rooms/search.html", {"form": form, "slots": slots})
