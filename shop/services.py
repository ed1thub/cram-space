import re
from decimal import Decimal
from uuid import UUID

from django.db import transaction
from django.db.models import F

from accounts.roles import MEMBER, STAFF, application_role
from circulation import clock
from circulation.models import BookTitle
from circulation.services import require_role
from rooms.library_policy import CAMPUS_NAMES

from .models import Order, SaleItem, StockSubmission

MAX_PRICE = Decimal("9999.99")
MAX_STOCK_CHANGE = 10000


class ShopError(ValueError):
    pass


def only_left(item):
    return f"Only {item.stock} {'copy' if item.stock == 1 else 'copies'} left."


def price_changed(item):
    return f"The price changed to ${item.price} each. Check the new total before paying."


@transaction.atomic
def save_sale_item(staff, *, title_id, campus, price, stock_change, token=None, shown_price=None):
    """Create or reprice a sale item and add stock_change to its current stock.

    A price left as shown on the form keeps the current price, which may be newer.
    """
    require_role(staff, STAFF)
    if campus not in CAMPUS_NAMES:
        raise ShopError("Choose a valid library.")
    if not BookTitle.objects.filter(pk=title_id).exists():
        raise ShopError("Choose a book from the catalogue.")
    if not price.is_finite() or not 0 < price <= MAX_PRICE or price != price.quantize(Decimal("0.01")):
        raise ShopError(f"Enter a price from 0.01 to {MAX_PRICE} with at most two decimals.")
    if not isinstance(stock_change, int) or abs(stock_change) > MAX_STOCK_CHANGE:
        raise ShopError(f"Add or remove a whole number of copies, up to {MAX_STOCK_CHANGE}.")

    previous = StockSubmission.objects.select_related("item").filter(token=token).first() if token else None
    if previous:
        item = previous.item
        if (item.title_id, item.campus, previous.price, previous.stock_change) != (title_id, campus, price, stock_change):
            raise ShopError("This form was already saved with different details. Reload the page and try again.")
        return item

    item = SaleItem.objects.filter(title_id=title_id, campus=campus).first() or SaleItem(
        title_id=title_id, campus=campus, stock=0
    )
    if item.stock + stock_change < 0:
        raise ShopError("Stock cannot go below zero.")
    if item.pk is None or price != shown_price:
        item.price = price
    item.stock += stock_change
    item.save()
    if token:
        StockSubmission.objects.create(token=token, item=item, price=price, stock_change=stock_change)
    return item


@transaction.atomic
def place_order(member, item_id, *, quantity, expected_total, card_last4, checkout_token):
    """Mock payment: take the stock and record the order. Nothing is charged."""
    require_role(member, MEMBER)
    try:
        token = UUID(str(checkout_token))
    except ValueError as error:
        raise ShopError("A valid checkout token is required.") from error

    previous = Order.objects.filter(member=member, checkout_token=token).first()
    if previous:
        if (previous.item_id, previous.quantity) != (item_id, quantity):
            raise ShopError("This checkout was already used for a different order. Start the checkout again.")
        return previous

    if not 1 <= quantity <= 5:
        raise ShopError("Choose from 1 to 5 copies.")
    item = SaleItem.objects.select_related("title").filter(pk=item_id).first()
    if item is None:
        raise ShopError("This book is no longer sold.")
    if item.stock == 0:
        raise ShopError("This book is sold out.")
    if quantity > item.stock:
        raise ShopError(only_left(item))
    if expected_total != item.price * quantity:
        raise ShopError(price_changed(item))
    if not re.fullmatch(r"[0-9]{4}", str(card_last4)):
        raise ShopError("Enter the last 4 digits of the card.")

    item.stock -= quantity
    item.save(update_fields=["stock"])
    return Order.objects.create(
        member=member, item=item, book_title=item.title.title, campus=item.campus, unit_price=item.price,
        quantity=quantity, card_last4=card_last4, checkout_token=token, paid_at=clock.now(),
    )


@transaction.atomic
def collect_order(staff, order_id):
    require_role(staff, STAFF)
    order = Order.objects.get(pk=order_id)
    if order.status == Order.Status.COLLECTED:
        return order
    if order.status == Order.Status.REFUNDED:
        raise ShopError("This order was refunded and cannot be collected.")
    order.status = Order.Status.COLLECTED
    order.collected_at = clock.now()
    order.collected_by = order.handled_by = staff
    order.save(update_fields=["status", "collected_at", "collected_by", "handled_by"])
    return order


@transaction.atomic
def refund_order(actor, order_id, *, reason=""):
    """Members refund their own uncollected order. Staff refund any order, with a reason."""
    is_staff = application_role(actor) == STAFF
    require_role(actor, STAFF if is_staff else MEMBER)
    orders = Order.objects.all() if is_staff else Order.objects.filter(member=actor)
    order = orders.get(pk=order_id)
    if order.status == Order.Status.REFUNDED:
        return order
    reason = reason.strip()
    if is_staff and not reason:
        raise ShopError("Give a reason for the refund.")
    if len(reason) > 200:
        raise ShopError("Keep the reason to 200 characters or fewer.")
    if order.status == Order.Status.COLLECTED:
        if not is_staff:
            raise ShopError("This order was already collected. Ask library staff about a refund.")
        # A returned book may be damaged, so staff add it back under Stock only if it can be sold.
    else:
        SaleItem.objects.filter(pk=order.item_id).update(stock=F("stock") + order.quantity)
    order.status = Order.Status.REFUNDED
    order.refunded_at = clock.now()
    order.handled_by = actor if is_staff else None
    order.refund_reason = reason
    order.save(update_fields=["status", "refunded_at", "handled_by", "refund_reason"])
    return order
