from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.roles import STAFF, STUDENT, application_role, role_required
from bookings.models import Booking
from rooms.library_policy import CAMPUS_NAMES, is_library_slot

from .catalogue import search_titles
from .forms import CatalogueForm, CheckoutForm, CopyForm, HoldRequestForm, LinkedPickupForm, ReadyForm, TitleForm
from .models import BookCopy, BookHold, BookLoan, BookTitle, CirculationEvent
from .services import CirculationError, set_copy_unavailable
from . import clock, policy, services


@never_cache
@role_required(STUDENT)
@require_safe
def catalogue(request):
    form = CatalogueForm({"q": request.GET.get("q", ""), "campus": request.GET.get("campus", "M")})
    page = None
    campus = None
    if form.is_valid():
        campus = form.cleaned_data["campus"]
        page = Paginator(search_titles(form.cleaned_data["q"], campus), 20).get_page(request.GET.get("page"))
    if page is not None:
        for book in page:
            book.request_token = uuid4()
    return render(request, "circulation/catalogue.html", {
        "form": form, "page": page, "campus": campus, "campus_name": CAMPUS_NAMES.get(campus),
        "query": request.GET.get("q", ""),
    }, status=200 if form.is_valid() else 400)


@never_cache
@role_required(STUDENT)
@require_safe
def my_library(request):
    holds = BookHold.objects.filter(student=request.user).select_related("title", "copy", "booking")
    return render(request, "circulation/my_library.html", {
        "holds": holds.filter(status__in=services.ACTIVE_HOLDS),
        "latest_hold": holds.exclude(status__in=services.ACTIVE_HOLDS).order_by("-closed_at", "-pk").first(),
        "loans": BookLoan.objects.filter(student=request.user, returned_at__isnull=True).select_related("copy__title"),
        "at": clock.now(),
    })


@never_cache
@role_required(STAFF)
@require_safe
def staff_workspace(request):
    query = request.GET.get("q", "").strip()
    titles = BookTitle.objects.filter(Q(title__icontains=query) | Q(catalogue_code__icontains=query))
    copies = BookCopy.objects.select_related("title").filter(
        Q(code__icontains=query) | Q(title__title__icontains=query)
    )
    holds = BookHold.objects.filter(status__in=services.ACTIVE_HOLDS).select_related("title", "student", "copy", "booking__slot__room")
    holds = holds.filter(Q(title__title__icontains=query) | Q(student__username__icontains=query) | Q(copy__code__icontains=query))
    loans = BookLoan.objects.filter(returned_at__isnull=True).select_related("student", "copy__title")
    loans = loans.filter(Q(student__username__icontains=query) | Q(copy__code__icontains=query) | Q(copy__title__title__icontains=query))
    events = CirculationEvent.objects.select_related("actor", "hold__student", "hold__title", "copy", "loan__student")
    events = events.filter(
        Q(copy__code__icontains=query) | Q(hold__title__title__icontains=query)
        | Q(hold__student__username__icontains=query) | Q(loan__student__username__icontains=query)
        | Q(actor__username__icontains=query)
    ) if query else events
    return render(request, "circulation/staff_workspace.html", {
        "events": Paginator(events, 15).get_page(request.GET.get("events_page")),
        "holds": Paginator(holds, 25).get_page(request.GET.get("holds_page")),
        "loans": Paginator(loans, 25).get_page(request.GET.get("loans_page")),
        "at": clock.now(),
        "query": query,
        "titles": Paginator(titles, 25).get_page(request.GET.get("titles_page")),
        "copies": Paginator(copies, 25).get_page(request.GET.get("copies_page")),
    })


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def inventory_form(request, kind, pk=None):
    model, form_class, code_field = (
        (BookTitle, TitleForm, "catalogue_code") if kind == "title"
        else (BookCopy, CopyForm, "code")
    )
    # Fetch inside the writer transaction so an edit cannot restore stale copy status.
    if request.method == "POST":
        try:
            with transaction.atomic():
                instance = get_object_or_404(model, pk=pk) if pk else None
                form = form_class(request.POST, instance=instance)
                if form.is_valid():
                    form.save()
                    messages.success(request, f"Book {kind} saved.")
                    return redirect("circulation:staff-workspace")
        except IntegrityError:
            if pk or not model.objects.filter(**{code_field: form.cleaned_data.get(code_field)}).exists():
                raise
            form.add_error(code_field, "This code is already registered.")
    else:
        instance = get_object_or_404(model, pk=pk) if pk else None
        form = form_class(instance=instance)
    return render(request, "circulation/staff_form.html", {
        "form": form, "title": f"{'Edit' if pk else 'Add'} book {kind}",
        "submit": "Save", "back_name": "circulation:staff-workspace",
    }, status=400 if request.method == "POST" else 200)


@never_cache
@role_required(STAFF)
@require_POST
def staff_copy_status(request, pk):
    status = request.POST.get("status")
    if status not in (BookCopy.Status.AVAILABLE, BookCopy.Status.UNAVAILABLE):
        return HttpResponseBadRequest("Choose a valid availability status.")
    get_object_or_404(BookCopy, pk=pk)
    try:
        set_copy_unavailable(pk, request.user, status == BookCopy.Status.UNAVAILABLE)
    except CirculationError as error:
        return action_error(request, error, "circulation:staff-workspace")
    messages.success(request, "Copy availability updated.")
    return redirect("circulation:staff-workspace")




def action_error(request, error, back_name, status=409):
    return render(request, "circulation/action_error.html", {
        "error": str(error), "back_name": back_name,
    }, status=status)


@never_cache
@role_required(STUDENT)
@require_POST
def request_hold(request, pk):
    get_object_or_404(BookTitle, pk=pk)
    form = HoldRequestForm(request.POST)
    if not form.is_valid():
        return action_error(request, "Invalid pickup request.", "circulation:catalogue", 400)
    try:
        services.request_hold(request.user, pk, **form.cleaned_data)
    except CirculationError as error:
        return action_error(request, error, "circulation:catalogue")
    messages.success(request, "Book request recorded. Staff will confirm when a copy is ready.")
    return redirect("circulation:my-library")


@never_cache
@role_required(STUDENT)
@require_POST
def cancel_hold(request, pk):
    get_object_or_404(BookHold, pk=pk, student=request.user)
    try:
        services.cancel_hold(request.user, pk)
    except CirculationError as error:
        return action_error(request, error, "circulation:my-library")
    messages.success(request, "Book request cancelled.")
    return redirect("circulation:my-library")


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def staff_ready(request, pk):
    hold = get_object_or_404(BookHold.objects.select_related("title", "student"), pk=pk)
    form = ReadyForm(request.POST if request.method == "POST" else None, hold=hold)
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            try:
                services.mark_hold_ready(request.user, pk, form.cleaned_data["copy"].pk)
            except CirculationError as error:
                form.add_error(None, str(error))
                status = 409
            else:
                messages.success(request, "Copy marked ready for its confirmed borrower.")
                return redirect("circulation:staff-workspace")
    return render(request, "circulation/staff_form.html", {
        "form": form, "title": "Confirm ready copy", "submit": "Confirm in custody",
        "description": f"{hold.title} · {hold.student.username} · {hold.get_campus_display()}",
        "back_name": "circulation:staff-workspace",
    }, status=status)


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def staff_checkout(request):
    initial = {"confirmation_token": uuid4()}
    if request.method != "POST" and request.GET.get("hold"):
        try:
            hold_id = int(request.GET["hold"])
        except ValueError:
            return HttpResponseBadRequest("Invalid pickup request.")
        hold = get_object_or_404(BookHold, pk=hold_id, status=BookHold.Status.READY)
        initial.update(student=hold.student.username, copy_code=hold.copy.code, hold_id=hold.pk)
    form = CheckoutForm(request.POST if request.method == "POST" else None, initial=initial)
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            data = form.cleaned_data
            student = get_user_model().objects.filter(username=data["student"]).first()
            copy = BookCopy.objects.filter(code=data["copy_code"]).first()
            if not student or not copy:
                form.add_error(None, "Select a valid student username and inventory code.")
            else:
                try:
                    services.checkout(request.user, student.pk, copy.pk,
                                      confirmation_token=data["confirmation_token"], hold_id=data["hold_id"])
                except (BookHold.DoesNotExist, CirculationError) as error:
                    form.add_error(None, str(error) if isinstance(error, CirculationError) else "Pickup request not found.")
                    status = 409
                else:
                    messages.success(request, "Physical checkout confirmed.")
                    return redirect("circulation:staff-workspace")
    return render(request, "circulation/staff_form.html", {
        "form": form, "title": "Confirm physical checkout", "submit": "Confirm checkout",
        "description": "Verify the student's identity and the inventory code on the physical book before confirming.",
        "back_name": "circulation:staff-workspace",
    }, status=status)


@never_cache
@login_required
@require_POST
def renew_loan(request, pk):
    role = application_role(request.user)
    if role not in (STUDENT, STAFF):
        raise PermissionDenied
    loans = BookLoan.objects.all()
    if role == STUDENT:
        loans = loans.filter(student=request.user)
    get_object_or_404(loans, pk=pk)
    back = "circulation:my-library" if role == STUDENT else "circulation:staff-workspace"
    try:
        services.renew_loan(request.user, pk)
    except CirculationError as error:
        return action_error(request, error, back)
    messages.success(request, "Loan renewed for another 14 calendar days.")
    return redirect(back)


@never_cache
@role_required(STAFF)
@require_POST
def staff_return(request, pk):
    get_object_or_404(BookLoan, pk=pk)
    try:
        services.return_loan(request.user, pk)
    except CirculationError as error:
        return action_error(request, error, "circulation:staff-workspace")
    messages.success(request, "Physical return confirmed.")
    return redirect("circulation:staff-workspace")


@never_cache
@role_required(STAFF)
@require_POST
def staff_expire(request):
    count = services.expire_due_holds()
    messages.success(request, f"Expired pickups processed: {count}.")
    return redirect("circulation:staff-workspace")




@never_cache
@role_required(STUDENT)
@require_http_methods(["GET", "HEAD", "POST"])
def linked_pickup(request, booking_id):
    booking = get_object_or_404(
        Booking.objects.for_student(request.user).select_related("slot__room"), pk=booking_id
    )
    campus = booking.slot.room.library_campus
    form = LinkedPickupForm(
        request.POST if request.method == "POST" else None,
        campus=campus, initial={"request_token": uuid4()},
    )
    if request.method != "POST" and (
        not is_library_slot(booking.slot) or not policy.session_window(booking, clock.now())
    ):
        return action_error(request, "This room reservation is outside the eligible pickup window.", "circulation:my-library")
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            try:
                services.request_hold(
                    request.user, form.cleaned_data["title"].pk, campus,
                    request_token=form.cleaned_data["request_token"], booking_id=booking.pk,
                )
            except CirculationError as error:
                form.add_error(None, str(error))
                status = 409
            else:
                messages.success(request, "Linked book pickup requested.")
                return redirect("circulation:my-library")
    return render(request, "circulation/linked_pickup.html", {
        "form": form, "booking": booking, "campus_name": CAMPUS_NAMES.get(campus),
    }, status=status)
