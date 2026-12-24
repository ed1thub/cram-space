from decimal import Decimal

from django.db import transaction

from accounts.roles import STAFF
from circulation.models import BookTitle
from circulation.services import require_role
from rooms.library_policy import CAMPUS_NAMES

from .models import SaleItem, StockSubmission

MAX_PRICE = Decimal("9999.99")


class ShopError(ValueError):
    pass


@transaction.atomic
def save_sale_item(staff, *, title_id, campus, price, stock_change, token=None):
    """Create or reprice a sale item and add stock_change to its current stock."""
    require_role(staff, STAFF)
    if campus not in CAMPUS_NAMES:
        raise ShopError("Choose a valid library.")
    if not BookTitle.objects.filter(pk=title_id).exists():
        raise ShopError("Choose a book from the catalogue.")
    if not 0 < price <= MAX_PRICE or price != price.quantize(Decimal("0.01")):
        raise ShopError(f"Enter a price from 0.01 to {MAX_PRICE} with at most two decimals.")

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
    item.price = price
    item.stock += stock_change
    item.save()
    if token:
        StockSubmission.objects.create(token=token, item=item, price=price, stock_change=stock_change)
    return item
