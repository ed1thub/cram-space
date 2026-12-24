from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import RedirectURLMixin
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.generic import FormView

from .forms import ProfileForm, SignUpForm
from .identity import create_account
from .roles import STAFF, MEMBER, application_role, role_required


def home(request):
    if not request.user.is_authenticated:
        return render(request, "home.html")
    role = application_role(request.user)
    if role == STAFF:
        return redirect("staff_dashboard")
    if role == MEMBER:
        return redirect("member_dashboard")
    raise PermissionDenied


@method_decorator([sensitive_post_parameters(), never_cache], name="dispatch")
class SignUpView(RedirectURLMixin, FormView):
    """Self sign-up always creates a Member. Staff accounts are made with seed_accounts."""

    template_name = "accounts/login.html"
    form_class = SignUpForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("home")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return super().get_context_data(signing_up=True, next=self.get_redirect_url(), **kwargs)

    def get_success_url(self):
        next_url = self.get_redirect_url()
        return reverse("welcome") + (f"?{urlencode({'next': next_url})}" if next_url else "")

    def form_valid(self, form):
        try:
            user = create_account(form.save(commit=False), MEMBER,
                                  address=form.cleaned_data["address"], phone=form.cleaned_data["phone"])
        except IntegrityError:
            if not form.email_used(form.cleaned_data["email"]):
                raise
            # Another account took the email between validation and saving.
            form.add_error("email", form.email_taken)
            return self.form_invalid(form)
        login(self.request, user)
        return super().form_valid(form)


@never_cache
@role_required(MEMBER)
def welcome(request):
    next_url = request.GET.get("next", "")
    if not url_has_allowed_host_and_scheme(next_url, {request.get_host()}, require_https=request.is_secure()):
        next_url = reverse("home")
    return render(request, "accounts/welcome.html", {"next_url": next_url})


@sensitive_post_parameters()
@never_cache
@role_required(MEMBER)
def account(request):
    form = ProfileForm(request.user, request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            form.save()
        except IntegrityError:
            if not form.email_used(form.cleaned_data["email"]):
                raise
            form.add_error("email", form.email_taken)
        else:
            messages.success(request, "Your details were saved.")
            return redirect("account")
    return render(request, "accounts/account.html", {"form": form})


@never_cache
@role_required(MEMBER)
def member_dashboard(request):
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
    return render(request, "accounts/member_dashboard.html", {
        "booking": booking, "room_day": day, "free_rooms": free_rooms, "room_timezone": library_timezone("M"),
        "form": RoomSearchForm(initial={"date": day, "party_size": 1}),
    })


@never_cache
@role_required(STAFF)
def staff_dashboard(request):
    from rooms.views import staff_schedule

    return staff_schedule(request)
