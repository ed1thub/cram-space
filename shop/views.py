import re
from datetime import timedelta
from uuid import uuid4

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.identity import person_match
from accounts.roles import MEMBER, STAFF, role_required, visitor_or_member
from circulation import clock
from circulation.catalogue import title_match
from circulation.models import BookTitle
from rooms.library_policy import CAMPUS_NAMES

from .forms import CardForm, CheckoutOrderForm, SaleItemForm, StockForm
from .models import Order, SaleItem
from .services import (ShopError, collect_order, only_left, place_order, price_changed, refund_order,
                       save_sale_item)

ORDER_FILTERS = (("paid", "To collect"), ("collected", "Collected"), ("refunded", "Refunded"))


def list_filters(request, default_campus=""):
    campus = request.GET.get("campus")
    return request.GET.get("q", "").strip()[:200], campus if campus in CAMPUS_NAMES else default_campus


@never_cache
@visitor_or_member
@require_safe
def shop_list(request):
    query, campus = list_filters(request, "M")
    rows = SaleItem.objects.select_related("title").filter(
        campus=campus, title__in=BookTitle.objects.filter(title_match(query)))
    return render(request, "shop/list.html", {
        "page": Paginator(rows, 20).get_page(request.GET.get("page")), "query": query,
        "campus": campus, "campus_name": CAMPUS_NAMES[campus], "campuses": CAMPUS_NAMES.items(),
    })


@sensitive_post_parameters()
@never_cache
@role_required(MEMBER)
@require_http_methods(["GET", "HEAD", "POST"])
def checkout(request, pk):
    item = get_object_or_404(SaleItem.objects.select_related("title"), pk=pk)
    if request.method != "POST":
        allowed = [str(number) for number in range(1, min(item.stock, 5) + 1)]
        quantity = request.GET.get("quantity", "")
        return checkout_page(request, item, int(quantity) if quantity in allowed else 1, uuid4(),
                             CardForm(), status=200 if item.stock else 409)

    order_form = CheckoutOrderForm(request.POST)
    if not order_form.is_valid():
        return render(request, "shop/checkout.html", {"item": item, "invalid": True}, status=400)
    data = order_form.cleaned_data
    card = CardForm(request.POST)
    if not card.is_valid():
        error = "No payment was taken. Check the card details below."
        if 0 < item.stock < data["quantity"]:
            error += f" {only_left(item)}"
        if data["expected_total"] != item.price * data["quantity"]:
            error += f" {price_changed(item)}"
        elif item.stock < data["quantity"]:
            error += " Check the new total before paying."
        return checkout_page(request, item, data["quantity"], data["checkout_token"], card,
                             error=error, status=400 if item.stock else 409)
    try:
        # No stock or price check here: a repeated POST must reach the first order.
        order = place_order(request.user, item.pk, card_last4=card.last4, **data)
    except ShopError as error:
        item.refresh_from_db()
        token = data["checkout_token"]
        if Order.objects.filter(member=request.user, checkout_token=token).exists():
            token = uuid4()
        return checkout_page(request, item, data["quantity"], token, card, error=str(error), status=409)
    return redirect("shop:receipt", order.pk)


def checkout_page(request, item, quantity, token, card, *, error="", status=200):
    quantity = max(1, min(quantity, item.stock, 5))
    return render(request, "shop/checkout.html", {
        "item": item, "quantity": quantity, "quantities": range(1, min(item.stock, 5) + 1),
        "total": item.price * quantity, "token": token, "card": card,
        # A sold out page already says so.
        "error": error if item.stock else "",
    }, status=status)


@never_cache
@role_required(MEMBER)
@require_safe
def receipt(request, pk):
    order = get_object_or_404(Order, pk=pk, member=request.user)
    return render(request, "shop/receipt.html", {"order": order})


@never_cache
@role_required(MEMBER)
@require_safe
def my_orders(request):
    page = Paginator(Order.objects.filter(member=request.user), 20).get_page(request.GET.get("page"))
    return render(request, "shop/my_orders.html", {"page": page})


@never_cache
@role_required(MEMBER)
@require_POST
def refund(request, pk):
    get_object_or_404(Order, pk=pk, member=request.user)
    try:
        refund_order(request.user, pk)
    except ShopError as error:
        return order_error(request, error, reverse("shop:my-orders"))
    messages.success(request, "The demo payment was refunded.")
    return redirect("shop:my-orders")


@never_cache
@role_required(STAFF)
@require_POST
def staff_collect(request, pk):
    return staff_order_action(request, pk, collect_order, "marked as collected")


@never_cache
@role_required(STAFF)
@require_POST
def staff_refund(request, pk):
    return staff_order_action(request, pk, refund_order, "refunded", reason=request.POST.get("reason", ""))


def staff_order_action(request, pk, action, done, **data):
    get_object_or_404(Order, pk=pk)
    back = staff_url(request, "orders")
    try:
        order = action(request.user, pk, **data)
    except ShopError as error:
        return order_error(request, error, back)
    messages.success(request, f"{order.number} {done}.")
    return redirect(back)


def order_error(request, error, back_url):
    return render(request, "circulation/action_error.html", {
        "heading": "Order action unavailable", "error": str(error), "back_url": back_url,
    }, status=409)


def staff_url(request, tab):
    """The staff page on this tab, keeping its filters."""
    query = request.GET.copy()
    query["tab"] = tab
    return f"{reverse('shop:staff')}?{query.urlencode()}"


def orders_page(request):
    query, campus = list_filters(request)
    status = request.GET.get("status", "paid")
    if status not in dict(ORDER_FILTERS):
        status = "paid"
    rows = Order.objects.select_related("member", "collected_by", "handled_by").filter(status=status).order_by("paid_at", "pk")
    if campus:
        rows = rows.filter(campus=campus)
    match = person_match("member", query)
    number = re.fullmatch(r"(?:cs-)?([0-9]+)", query, re.IGNORECASE)
    if number:
        match |= Q(pk=int(number[1]))
    return render(request, "shop/staff.html", {
        "tab": "orders", "page": Paginator(rows.filter(match), 25).get_page(request.GET.get("page")),
        "query": query, "campus_filter": campus, "campuses": CAMPUS_NAMES.items(),
        "status": status, "statuses": ORDER_FILTERS, "uncollected_before": clock.now() - timedelta(days=14),
    })


@never_cache
@role_required(STAFF)
@require_http_methods(["GET", "HEAD", "POST"])
def staff(request):
    if request.method != "POST":
        return staff_page(request) if request.GET.get("tab") == "stock" else orders_page(request)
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
                              stock_change=data["stock_change"], token=data["token"],
                              shown_price=data.get("shown_price"))
    except ShopError as error:
        form.add_error(None, str(error))
        return staff_page(request, status=409, **failed)
    messages.success(request, f"Saved {item}. Stock is now {item.stock}.")
    return redirect(staff_url(request, "stock"))


def staff_page(request, *, add_form=None, item=None, item_form=None, status=200):
    query, campus = list_filters(request)
    rows = SaleItem.objects.select_related("title").filter(title__title__icontains=query)
    if campus:
        rows = rows.filter(campus=campus)
    page = Paginator(rows, 25).get_page(request.GET.get("page"))
    for row in page:
        if item and row.pk == item.pk:
            row.form = item_form
        else:
            row.form = StockForm(initial={"price": row.price, "shown_price": row.price}, auto_id=f"id_item{row.pk}_%s")
    return render(request, "shop/staff.html", {
        "tab": "stock", "page": page, "query": query, "campus_filter": campus, "campuses": CAMPUS_NAMES.items(),
        "add_form": add_form or SaleItemForm(), "failed_item": item, "failed_form": item_form,
        # Its row already shows the errors.
        "failed_on_page": bool(item) and any(row.pk == item.pk for row in page),
    }, status=status)
