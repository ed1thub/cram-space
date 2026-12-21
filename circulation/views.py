from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import HttpResponseBadRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.roles import STAFF, STUDENT, role_required
from rooms.library_policy import CAMPUS_NAMES

from .catalogue import search_titles
from .forms import CatalogueForm, CopyForm, TitleForm
from .models import BookCopy, BookTitle
from .services import CirculationError, set_copy_unavailable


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
    return render(request, "circulation/catalogue.html", {
        "form": form, "page": page, "campus": campus, "campus_name": CAMPUS_NAMES.get(campus),
        "query": request.GET.get("q", ""),
    }, status=200 if form.is_valid() else 400)


@never_cache
@role_required(STUDENT)
@require_safe
def my_library(request):
    return render(request, "circulation/my_library.html")


@never_cache
@role_required(STAFF)
@require_safe
def staff_workspace(request):
    query = request.GET.get("q", "").strip()
    titles = BookTitle.objects.filter(Q(title__icontains=query) | Q(catalogue_code__icontains=query))
    copies = BookCopy.objects.select_related("title").filter(
        Q(code__icontains=query) | Q(title__title__icontains=query)
    )
    return render(request, "circulation/staff_workspace.html", {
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
        return HttpResponse(str(error), status=409)
    messages.success(request, "Copy availability updated.")
    return redirect("circulation:staff-workspace")

