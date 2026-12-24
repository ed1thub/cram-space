from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib.auth.views import RedirectURLMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.decorators import method_decorator
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.generic import FormView

from .forms import SignUpForm
from .roles import STAFF, STUDENT, application_role, role_required


@login_required
def home(request):
    role = application_role(request.user)
    if role == STAFF:
        return redirect("staff_dashboard")
    if role == STUDENT:
        return redirect("student_dashboard")
    raise PermissionDenied


@method_decorator([sensitive_post_parameters(), never_cache], name="dispatch")
class SignUpView(RedirectURLMixin, FormView):
    """Self sign-up always creates a Student. Staff accounts are made with seed_accounts."""

    template_name = "accounts/login.html"
    form_class = SignUpForm
    next_page = "home"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("home")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return super().get_context_data(signing_up=True, next=self.get_redirect_url(), **kwargs)

    def form_valid(self, form):
        with transaction.atomic():
            user = form.save()
            user.groups.add(Group.objects.get_or_create(name=STUDENT)[0])
        login(self.request, user)
        return super().form_valid(form)


@never_cache
@role_required(STUDENT)
def student_dashboard(request):
    from bookings.models import Booking
    from bookings.views import prepare_booking
    from rooms.availability import library_slots, summarize_availability, with_availability
    from rooms.forms import RoomSearchForm
    from rooms.library_policy import library_timezone
    from rooms.views import next_search_date

    current_time = now()
    booking = (
        Booking.objects.for_student(request.user).active()
        .filter(slot__ends_at__gt=current_time)
        .select_related("slot__room").order_by("slot__starts_at", "pk").first()
    )
    if booking:
        prepare_booking(booking, current_time)
    day = next_search_date()
    free_rooms = {}
    for row in summarize_availability(with_availability(library_slots(day, "M")), "M"):
        if row["reserve_count"]:
            free_rooms.setdefault(row["room_type"], row)
    return render(request, "accounts/student_dashboard.html", {
        "booking": booking, "room_day": day, "free_rooms": free_rooms, "room_timezone": library_timezone("M"),
        "form": RoomSearchForm(initial={"date": day, "party_size": 1}),
    })


@never_cache
@role_required(STAFF)
def staff_dashboard(request):
    from rooms.views import staff_schedule

    return staff_schedule(request)
