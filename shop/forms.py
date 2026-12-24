from decimal import Decimal
from uuid import uuid4

from django import forms

from circulation.models import CAMPUS_CHOICES, BookTitle

from .services import MAX_PRICE


class StockForm(forms.Form):
    price = forms.DecimalField(
        label="Price in AUD, GST included", min_value=Decimal("0.01"), max_value=MAX_PRICE, decimal_places=2,
    )
    stock_change = forms.IntegerField(
        label="Add or remove copies", initial=0, min_value=-10000, max_value=10000,
        help_text="Use a negative number to remove copies.",
    )
    token = forms.UUIDField(widget=forms.HiddenInput, initial=uuid4)


class SaleItemForm(StockForm):
    title = forms.ModelChoiceField(queryset=BookTitle.objects.all(), label="Book")
    campus = forms.ChoiceField(label="Library", choices=(("", "Choose a library"), *CAMPUS_CHOICES))
    field_order = ("title", "campus", "price", "stock_change")
