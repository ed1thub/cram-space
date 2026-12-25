from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Case, Exists, OuterRef, Q, When
from django.db.models.functions import Lower
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.identity import member_number_for, person_label, person_match
from accounts.roles import STAFF, MEMBER, application_role, role_required, visitor_or_member
from bookings.models import Booking
from rooms.library_policy import CAMPUS_NAMES, is_library_slot
from shop.models import SaleItem

from .catalogue import inventory_titles, search_titles, title_match
from .forms import CatalogueForm, CheckoutForm, CopyBatchForm, CopyForm, HoldRequestForm, LinkedPickupForm, ReadyForm, TitleForm
from .models import BookCopy, BookHold, BookLoan, BookTitle, CirculationEvent
from .services import CirculationError, set_copy_unavailable
from . import clock, policy, services


@never_cache
@visitor_or_member
@require_safe
def catalogue(request):
    form = CatalogueForm({"q": request.GET.get("q", ""), "campus": request.GET.get("campus", "M")})
    page = None
    campus = None
    if form.is_valid():
        campus = form.cleaned_data["campus"]
        page = Paginator(search_titles(form.cleaned_data["q"], campus), 20).get_page(request.GET.get("page"))
    if page is not None:
        at = clock.now()
        requested_titles = set()
        if request.user.is_authenticated:
            requested_titles = set(BookHold.objects.filter(
                student=request.user, campus=campus, status__in=services.ACTIVE_HOLDS,
            ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=at)).values_list("title_id", flat=True))
        for_sale = {item.title_id: item for item in SaleItem.objects.filter(
            campus=campus, stock__gt=0, title__in=[book.pk for book in page])}
        queues = services.eligible_queues([book.pk for book in page], at)
        for book in page:
            book.sale_item = for_sale.get(book.pk)
            book.has_active_request = book.pk in requested_titles
            book.request_token = uuid4()
            book.waiting_count = len(queues[book.pk, campus])
    return render(request, "circulation/catalogue.html", {
        "form": form, "page": page, "campus": campus, "campus_name": CAMPUS_NAMES.get(campus),
        "query": request.GET.get("q", ""),
    }, status=200 if form.is_valid() else 400)


@never_cache
@visitor_or_member
@require_safe
def catalogue_suggestions(request):
    form = CatalogueForm({"q": request.GET.get("q", ""), "campus": request.GET.get("campus", "M")})
    if not form.is_valid():
        return JsonResponse({"suggestions": []}, status=400)
    query, campus = form.cleaned_data["q"], form.cleaned_data["campus"]
    suggestions = []
    if query:
        suggestions = list(BookTitle.objects.filter(title_match(query), copies__campus=campus)
                           .distinct().order_by("title", "catalogue_code")
                           .values("title", "author", "subject")[:8])
    return JsonResponse({"suggestions": suggestions})



@never_cache
@role_required(MEMBER)
@require_safe
def my_library(request):
    holds = BookHold.objects.filter(student=request.user).select_related("title", "copy", "booking")
    loans = BookLoan.objects.filter(student=request.user).select_related("copy__title")
    at = clock.now()
    history = request.GET.get("view") == "history"
    context = {"history": history, "at": at}
    if history:
        context.update(
            past_holds=Paginator(holds.exclude(status__in=services.ACTIVE_HOLDS).order_by("-closed_at", "-pk"), 15).get_page(request.GET.get("requests_page")),
            past_loans=Paginator(loans.filter(returned_at__isnull=False).order_by("-returned_at", "-pk"), 15).get_page(request.GET.get("loans_page")),
        )
    else:
        active_loans = list(loans.filter(returned_at__isnull=True))
        queues = services.eligible_queues([loan.copy.title_id for loan in active_loans], at)
        for loan in active_loans:
            loan.renewal_block_reason = services.renewal_block_reason(loan, at, queues)
        return_first = ""
        if any(loan.due_at <= at for loan in active_loans):
            return_first = "your overdue book"
        elif len(active_loans) >= policy.MAX_ACTIVE_LOANS:
            return_first = "one of your five loans"
        context.update(
            holds=holds.filter(status__in=services.ACTIVE_HOLDS),
            return_first=return_first,
            latest_hold=holds.exclude(status__in=services.ACTIVE_HOLDS).order_by("-closed_at", "-pk").first(),
            loans=active_loans,
        )
    return render(request, "circulation/my_library.html", context)


STAFF_TABS = (
    ("holds", "Hold queue"),
    ("loans", "Active loans"),
    ("books", "Books"),
)
LOAN_FILTERS = (("all", "All active loans"), ("overdue", "Overdue"), ("current", "Not overdue"))
LOAN_SORTS = (("earliest", "Earliest due first"), ("latest", "Latest due first"), ("alphabetical", "Title A–Z"))


def staff_tab_url(tab, request=None, **params):
    if request is not None:
        source = request.POST if request.method == "POST" else request.GET
        for name in ("q", "page", "filter", "sort", "campus"):
            if source.get(name) and (name not in ("filter", "sort") or tab == "loans") and (name != "campus" or tab in ("holds", "loans")):
                params.setdefault(name, source[name])
        if tab == "books":
            for name in ("book_q", "book_page"):
                if source.get(name):
                    params.setdefault(name, source[name])
    return reverse("circulation:staff-workspace", query={"tab": tab, **params})


def staff_holds(campus):
    rows = BookHold.objects.filter(status__in=services.ACTIVE_HOLDS)
    return rows.filter(campus=campus) if campus else rows


def staff_loans(campus, loan_filter, at):
    rows = BookLoan.objects.filter(returned_at__isnull=True)
    if campus:
        rows = rows.filter(copy__campus=campus)
    if loan_filter == "overdue":
        rows = rows.filter(due_at__lte=at)
    elif loan_filter == "current":
        rows = rows.filter(due_at__gt=at)
    return rows


@never_cache
@role_required(STAFF)
@require_safe
def staff_suggestions(request):
    """Predict searches for the open staff tab, using only records that tab can show."""
    query = request.GET.get("q", "").strip()[:200]
    campus = request.GET.get("campus", "")
    if campus not in CAMPUS_NAMES:
        campus = ""
    tab = request.GET.get("tab", "holds")
    if tab == "loans":
        rows = staff_loans(campus, request.GET.get("filter", "all"), clock.now())
        fields = (("copy__title__title", "Book"), ("copy__code", "Inventory code"))
    elif tab == "books" and request.GET.get("title"):
        try:
            rows = BookCopy.objects.filter(title_id=int(request.GET["title"]))
        except (ValueError, OverflowError):
            return JsonResponse({"suggestions": []}, status=400)
        if campus:
            rows = rows.filter(campus=campus)
        fields = (("code", "Inventory code"), ("location", "Shelf"))
    elif tab == "books":
        rows = BookTitle.objects.all()
        fields = (("title", "Book"), ("author", "Author"), ("subject", "Subject"), ("isbn", "ISBN"),
                  ("catalogue_code", "Book reference"), ("copies__code", "Inventory code"), ("copies__location", "Shelf"))
    else:
        rows = staff_holds(campus)
        fields = (("title__title", "Book"), ("copy__code", "Inventory code"))
    suggestions = []
    if query:
        for field, label in fields:
            values = rows.filter(**{f"{field}__icontains": query}).order_by(field).values_list(field, flat=True).distinct()[:8]
            suggestions += [(not value.lower().startswith(query.lower()), value, label) for value in values]
        if tab != "books":
            matched = rows.filter(person_match("student", query)).values("student_id")
            starts = Q(first_name__istartswith=query) | Q(last_name__istartswith=query) | Q(username__startswith=query)
            members = get_user_model().objects.filter(pk__in=matched).annotate(
                rank=Case(When(starts, then=0), default=1),
            ).order_by("rank", "first_name", "last_name", "username")[:8]
            people = [(member.rank, person_label(member), "Member") for member in members]
            # Half the list goes to people first, so neither people nor books crowd out the other.
            suggestions = people[:4] + suggestions + people[4:]
        suggestions.sort(key=lambda item: item[0])
    return JsonResponse({"suggestions": [{"title": title, "detail": label} for _, title, label in suggestions[:8]]})


@never_cache
@role_required(STAFF)
@require_safe
def staff_workspace(request):
    requested_tab = request.GET.get("tab", "holds")
    tab = "books" if requested_tab in ("titles", "copies", "audit") else requested_tab
    if tab not in dict(STAFF_TABS):
        tab = "holds"
    query = request.GET.get("q", "").strip()[:200]
    campus = request.GET.get("campus", "")
    if campus not in CAMPUS_NAMES:
        campus = ""
    at = clock.now()
    context = {"tab": tab, "tabs": STAFF_TABS, "query": query, "at": at, "campus_filter": campus, "campuses": CAMPUS_NAMES.items()}
    page_number = request.GET.get("page") or request.GET.get(f"{'events' if requested_tab == 'audit' else requested_tab}_page")

    if tab == "holds":
        rows = staff_holds(campus).select_related("title", "student", "copy", "booking__slot__room")
        rows = rows.filter(Q(title__title__icontains=query) | person_match("student", query) | Q(copy__code__icontains=query))
    elif tab == "loans":
        loan_filter = request.GET.get("filter", "all")
        sort = request.GET.get("sort", "earliest")
        if loan_filter not in dict(LOAN_FILTERS):
            loan_filter = "all"
        if sort not in dict(LOAN_SORTS):
            sort = "earliest"
        rows = staff_loans(campus, loan_filter, at).select_related("student__profile", "copy__title")
        rows = rows.filter(person_match("student", query) | Q(copy__code__icontains=query) | Q(copy__title__title__icontains=query))
        order = {"earliest": ("due_at", "pk"), "latest": ("-due_at", "-pk"), "alphabetical": (Lower("copy__title__title"), "due_at", "pk")}
        rows = rows.order_by(*order[sort])
        context.update(loan_filter=loan_filter, loan_filters=LOAN_FILTERS, sort=sort, loan_sorts=LOAN_SORTS, sort_label=dict(LOAN_SORTS)[sort])
    else:  # Books: find the book first, then manage its copies or review its history.
        selected_title = None
        book_view = "activity" if requested_tab == "audit" or request.GET.get("view") == "activity" else "copies"
        if request.GET.get("title"):
            try:
                title_id = int(request.GET["title"])
            except (ValueError, OverflowError):
                return HttpResponseBadRequest("Invalid catalogue title.")
            selected_title = get_object_or_404(inventory_titles(), pk=title_id)
        books = inventory_titles()
        if query:
            copy_matches = BookCopy.objects.filter(title_id=OuterRef("pk")).filter(Q(code__icontains=query) | Q(location__icontains=query))
            books = books.filter(title_match(query) | Q(catalogue_code__icontains=query) | Q(isbn__icontains=query) | Exists(copy_matches))
        # Old audit search links continue to open the matching book's history.
        if requested_tab == "audit" and query and not selected_title:
            matches = list(books[:2])
            if len(matches) == 1:
                selected_title = matches[0]
        context.update(selected_title=selected_title, book_view=book_view,
                       book_query=request.GET.get("book_q", "")[:200], book_page=request.GET.get("book_page", ""))
        if selected_title and book_view == "activity":
            rows = CirculationEvent.objects.filter(
                Q(hold__title=selected_title) | Q(copy__title=selected_title) | Q(loan__copy__title=selected_title)
            ).select_related("actor", "hold__student", "copy", "loan__student")
        elif selected_title:
            rows = selected_title.copies.order_by("campus", "code")
            if query:
                rows = rows.filter(Q(code__icontains=query) | Q(location__icontains=query))
            if campus:
                rows = rows.filter(campus=campus)
        else:
            rows = books
    context["page"] = Paginator(rows, 15 if context.get("book_view") == "activity" else 25).get_page(page_number)
    if tab == "loans":
        queues = services.eligible_queues([loan.copy.title_id for loan in context["page"]], at)
        for loan in context["page"]:
            loan.renewal_block_reason = services.renewal_block_reason(loan, at, queues)
    if tab == "holds":
        context["expired_pickups"] = BookHold.objects.filter(
            status__in=services.ACTIVE_HOLDS, expires_at__lte=at
        ).count()
        titles = [hold.title_id for hold in context["page"]]
        queues = services.eligible_queues(titles, at)
        available_copies = set(BookCopy.objects.filter(
            title__in=titles, status=BookCopy.Status.AVAILABLE).values_list("title_id", "campus"))
        overdue_members = set(services.overdue_loans(at).filter(
            student__in=[hold.student_id for hold in context["page"]]).values_list("student_id", flat=True))
        full_members = set(services.members_at_loan_limit())
        for hold in context["page"]:
            if hold.status != BookHold.Status.WAITING:
                continue
            key = (hold.title_id, hold.campus)
            first = next(iter(queues[key]), None)
            available = key in available_copies
            hold.can_mark_ready = first is not None and first.pk == hold.pk and available
            if hold.student_id in overdue_members:
                hold.ready_hint = "Member has an overdue loan. The next member can be served."
            elif hold.student_id in full_members:
                hold.ready_hint = "Member has five active loans. The next member can be served."
            elif not first or (first.requested_at, first.pk) > (hold.requested_at, hold.pk):
                hold.ready_hint = "Pickup is currently ineligible."
            elif first.pk != hold.pk:
                hold.ready_hint = "Earlier request in queue."
            elif not available:
                hold.ready_hint = "Waiting for an available copy."
    return render(request, "circulation/staff_workspace.html", context)


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def add_title_copies(request, pk):
    title = get_object_or_404(BookTitle, pk=pk)
    form = CopyBatchForm(request.POST if request.method == "POST" else None)
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            try:
                count = services.register_copies(request.user, title, **form.cleaned_data)
            except CirculationError as error:
                form.add_error(None, str(error))
                status = 409
            else:
                messages.success(request, f"Registration confirmed for {count} copies of {title.title}.")
                return redirect(staff_tab_url("books", request, title=title.pk))
    source = request.POST if request.method == "POST" else request.GET
    manual_query = {"title": title.pk, **{name: source[name] for name in ("book_q", "book_page") if source.get(name)}}
    return render(request, "circulation/staff_form.html", {
        "form": form, "title": "Add copies", "submit": "Add copies",
        "description": title.title, "back_url": staff_tab_url("books", request, title=title.pk),
        "manual_copy_url": reverse("circulation:staff-copy-add", query=manual_query),
    }, status=status)


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def inventory_form(request, kind, pk=None):
    model, form_class, code_field = (
        (BookTitle, TitleForm, "catalogue_code") if kind == "title"
        else (BookCopy, CopyForm, "code")
    )
    batch_form = None
    initial = {}
    selected_book = None
    if kind == "copy" and pk is None and request.GET.get("title"):
        try:
            title_id = int(request.GET["title"])
        except (ValueError, OverflowError):
            return HttpResponseBadRequest("Invalid book reference.")
        selected_book = get_object_or_404(BookTitle, pk=title_id)
        initial["title"] = selected_book.pk
    if kind == "title" and pk is None:
        batch_form = CopyBatchForm(request.POST if request.method == "POST" else None, optional=True)
    if request.method == "POST":
        try:
            with transaction.atomic():
                instance = get_object_or_404(model, pk=pk) if pk else None
                form = form_class(request.POST, instance=instance, initial=initial)
                if form.is_valid() and (batch_form is None or batch_form.is_valid()):
                    saved = form.save()
                    if kind == "copy" and pk is None:
                        CirculationEvent.objects.create(kind=CirculationEvent.Kind.COPY_STATUS, at=clock.now(),
                                                        actor=request.user, copy=saved, reason="Physical copy registered as available.")
                    quantity = 0
                    if batch_form is not None:
                        quantity = batch_form.cleaned_data.get("quantity") or 0
                        if quantity:
                            services.register_copies(request.user, saved, **batch_form.cleaned_data,
                                                     registration_token=form.cleaned_data["registration_token"])
                    messages.success(request, ("Book details saved." if kind == "title" else "Physical copy saved.") + (f" Added {quantity} physical copies." if quantity else ""))
                    return redirect(staff_tab_url("books", request, title=saved.pk if kind == "title" else saved.title_id))
        except CirculationError as error:
            form.add_error(None, str(error))
        except IntegrityError:
            if pk or not model.objects.filter(**{code_field: form.cleaned_data.get(code_field)}).exists():
                raise
            form.add_error(code_field, "This code is already registered.")
    else:
        instance = get_object_or_404(model, pk=pk) if pk else None
        form = form_class(instance=instance, initial=initial)
    if instance:
        selected_book = instance if kind == "title" else instance.title
    back_url = staff_tab_url("books", request, title=selected_book.pk) if selected_book else staff_tab_url("books", request)
    description = f"{instance.code} · {instance.title.title} · {instance.get_campus_display()}" if pk and kind == "copy" else ""
    return render(request, "circulation/staff_form.html", {
        "form": form, "batch_form": batch_form, "title": ("Edit book details" if pk else "Add a book") if kind == "title" else ("Edit copy location" if pk else "Register copy with existing code"),
        "submit": "Save", "back_url": back_url, "description": description,
    }, status=400 if request.method == "POST" else 200)



@never_cache
@role_required(STAFF)
@require_POST
def staff_copy_status(request, pk):
    status = request.POST.get("status")
    if status not in (BookCopy.Status.AVAILABLE, BookCopy.Status.UNAVAILABLE):
        return HttpResponseBadRequest("Choose a valid availability status.")
    copy = get_object_or_404(BookCopy, pk=pk)
    try:
        set_copy_unavailable(pk, request.user, status == BookCopy.Status.UNAVAILABLE)
    except CirculationError as error:
        return action_error(request, error, "circulation:staff-workspace", back_url=staff_tab_url("books", request, title=copy.title_id))
    messages.success(request, "Copy availability updated.")
    return redirect(staff_tab_url("books", request, title=copy.title_id))




def action_error(request, error, back_name, status=409, *, back_url=None):
    return render(request, "circulation/action_error.html", {
        "error": str(error), "back_name": back_name, "back_url": back_url,
    }, status=status)


@never_cache
@role_required(MEMBER)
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
@role_required(MEMBER)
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
                return redirect(staff_tab_url("holds", request))
    return render(request, "circulation/staff_form.html", {
        "form": form, "title": "Confirm ready copy", "submit": "Confirm in custody",
        "description": f"{hold.title} · {person_label(hold.student)} · {hold.get_campus_display()}",
        "back_url": staff_tab_url("holds", request),
        "return_campus": request.POST.get("campus") or request.GET.get("campus"),
    }, status=status)


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def staff_checkout(request):
    source = request.POST if request.method == "POST" else request.GET
    return_tab = "loans" if source.get("tab") == "loans" else "holds"
    initial = {"confirmation_token": uuid4()}
    hold = None
    if request.method != "POST" and request.GET.get("hold"):
        try:
            hold_id = int(request.GET["hold"])
        except ValueError:
            return HttpResponseBadRequest("Invalid pickup request.")
        hold = get_object_or_404(BookHold.objects.select_related("student", "copy"),
                                 pk=hold_id, status=BookHold.Status.READY)
        initial.update(student=hold.student.username, copy_code=hold.copy.code, hold_id=hold.pk)
    form = CheckoutForm(request.POST if request.method == "POST" else None, initial=initial)
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            data = form.cleaned_data
            student = get_user_model().objects.filter(username=member_number_for(data["student"])).first()
            copies = list(BookCopy.objects.filter(code__iexact=data["copy_code"]))
            # Older codes may differ only by case, so an inexact match must be the only one.
            copy = next((item for item in copies if item.code == data["copy_code"]), copies[0] if len(copies) == 1 else None)
            if not student or not copy:
                form.add_error(None, "Select a valid member number or email and inventory code.")
            else:
                try:
                    services.checkout(request.user, student.pk, copy.pk,
                                      confirmation_token=data["confirmation_token"], hold_id=data["hold_id"])
                except (BookHold.DoesNotExist, CirculationError) as error:
                    form.add_error(None, str(error) if isinstance(error, CirculationError) else "Pickup request not found.")
                    status = 409
                else:
                    messages.success(request, f"Checkout recorded for {person_label(student)}. Match this name to photo ID before handing over the book.")
                    return redirect(staff_tab_url("loans"))
    description = "Check photo ID against the member's name, then check the inventory code on the book."
    if form.is_bound and form.cleaned_data.get("hold_id"):
        hold = BookHold.objects.select_related("student").filter(
            pk=form.cleaned_data["hold_id"], status=BookHold.Status.READY).first()
    if hold:
        description = f"Collecting: {person_label(hold.student)}. {description}"
    return render(request, "circulation/staff_form.html", {
        "form": form, "title": "Confirm physical checkout", "submit": "Confirm checkout",
        "description": description,
        "back_url": staff_tab_url(return_tab, request), "return_tab": return_tab,
        "return_campus": source.get("campus", ""), "return_filter": source.get("filter", ""), "return_sort": source.get("sort", ""),
    }, status=status)


@never_cache
@login_required
@require_POST
def renew_loan(request, pk):
    role = application_role(request.user)
    if role not in (MEMBER, STAFF):
        raise PermissionDenied
    loans = BookLoan.objects.all()
    if role == MEMBER:
        loans = loans.filter(student=request.user)
    get_object_or_404(loans, pk=pk)
    back = "circulation:my-library" if role == MEMBER else "circulation:staff-workspace"
    try:
        services.renew_loan(request.user, pk)
    except CirculationError as error:
        return action_error(request, error, back, back_url=staff_tab_url("loans", request) if role == STAFF else None)
    messages.success(request, "Loan renewed for another 14 calendar days.")
    return redirect(back if role == MEMBER else staff_tab_url("loans", request))


@never_cache
@role_required(STAFF)
@require_POST
def staff_return(request, pk):
    get_object_or_404(BookLoan, pk=pk)
    try:
        services.return_loan(request.user, pk)
    except CirculationError as error:
        return action_error(request, error, "circulation:staff-workspace", back_url=staff_tab_url("loans", request))
    messages.success(request, "Physical return confirmed.")
    return redirect(staff_tab_url("loans", request))


@never_cache
@role_required(STAFF)
@require_POST
def staff_expire(request):
    count = services.expire_due_holds()
    messages.success(request, f"Expired pickups processed: {count}.")
    return redirect(staff_tab_url("holds", request))




@never_cache
@role_required(MEMBER)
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
