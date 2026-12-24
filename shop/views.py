from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from accounts.roles import STAFF, role_required
from rooms.library_policy import CAMPUS_NAMES

from .forms import SaleItemForm, StockForm
from .models import SaleItem
from .services import ShopError, save_sale_item


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def staff(request):
    if request.method != "POST":
        return staff_page(request)
    form = SaleItemForm(request.POST)
    if not form.is_valid():
        return staff_page(request, add_form=form, status=400)
    data = form.cleaned_data
    return save_and_redirect(request, form, data["title"].pk, data["campus"], add_form=form)


@never_cache
@role_required(STAFF)
@require_POST
def staff_item(request, pk):
    item = get_object_or_404(SaleItem.objects.select_related("title"), pk=pk)
    form = StockForm(request.POST, auto_id=f"id_item{pk}_%s")
    if not form.is_valid():
        return staff_page(request, item=item, item_form=form, status=400)
    return save_and_redirect(request, form, item.title_id, item.campus, item=item, item_form=form)


def save_and_redirect(request, form, title_id, campus, **failed):
    data = form.cleaned_data
    try:
        item = save_sale_item(request.user, title_id=title_id, campus=campus, price=data["price"],
                              stock_change=data["stock_change"], token=data["token"])
    except ShopError as error:
        form.add_error(None, str(error))
        return staff_page(request, status=409, **failed)
    messages.success(request, f"Saved {item}. Stock is now {item.stock}.")
    query = request.GET.urlencode()
    return redirect(reverse("shop:staff") + (f"?{query}" if query else ""))


def staff_page(request, *, add_form=None, item=None, item_form=None, status=200):
    query = request.GET.get("q", "").strip()[:200]
    campus = request.GET.get("campus", "")
    if campus not in CAMPUS_NAMES:
        campus = ""
    rows = SaleItem.objects.select_related("title").filter(title__title__icontains=query)
    if campus:
        rows = rows.filter(campus=campus)
    page = Paginator(rows, 25).get_page(request.GET.get("page"))
    for row in page:
        if item and row.pk == item.pk:
            row.form = item_form
        else:
            row.form = StockForm(initial={"price": row.price}, auto_id=f"id_item{row.pk}_%s")
    return render(request, "shop/staff.html", {
        "page": page, "query": query, "campus_filter": campus, "campuses": CAMPUS_NAMES.items(),
        "add_form": add_form or SaleItemForm(), "failed_item": item, "failed_form": item_form,
    }, status=status)
