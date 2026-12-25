import re
from decimal import Decimal
from uuid import uuid4

from django import forms
from django.utils import timezone

from circulation import clock
from circulation.models import CAMPUS_CHOICES, BookTitle

from .services import MAX_PRICE, MAX_STOCK_CHANGE


class StockForm(forms.Form):
    price = forms.DecimalField(
        label="Price in AUD, GST included", min_value=Decimal("0.01"), max_value=MAX_PRICE, decimal_places=2,
    )
    stock_change = forms.IntegerField(
        label="Add or remove copies", initial=0, min_value=-MAX_STOCK_CHANGE, max_value=MAX_STOCK_CHANGE,
        help_text="Use a negative number to remove copies.",
    )
    token = forms.UUIDField(widget=forms.HiddenInput, initial=uuid4)
    shown_price = forms.DecimalField(widget=forms.HiddenInput, required=False)


class SaleItemForm(StockForm):
    shown_price = None
    title = forms.ModelChoiceField(queryset=BookTitle.objects.all(), label="Book")
    campus = forms.ChoiceField(label="Library", choices=(("", "Choose a library"), *CAMPUS_CHOICES))
    field_order = ("title", "campus", "price", "stock_change")


class CheckoutOrderForm(forms.Form):
    """The hidden fields of the checkout page."""

    quantity = forms.IntegerField(min_value=1, max_value=5)
    checkout_token = forms.UUIDField()
    expected_total = forms.DecimalField(max_digits=10, decimal_places=2)


class SecretInput(forms.TextInput):
    """Never sends the typed value back to the browser."""

    def format_value(self, value):
        return None


class CardForm(forms.Form):
    """Mock card details: checked for shape only, never saved."""

    card_number = forms.CharField(label="Card number", widget=SecretInput(attrs={"autocomplete": "off", "inputmode": "numeric"}))
    expiry = forms.CharField(label="Expiry (MM/YY)", widget=forms.TextInput(attrs={"autocomplete": "off"}))
    cvc = forms.CharField(label="CVC", widget=SecretInput(attrs={"autocomplete": "off", "inputmode": "numeric"}))
    card_name = forms.CharField(label="Name on card", max_length=100, widget=forms.TextInput(attrs={"autocomplete": "off"}))

    def clean_card_number(self):
        number = re.sub(r"[ -]", "", self.cleaned_data["card_number"])
        if not re.fullmatch(r"[0-9]{16}", number):
            raise forms.ValidationError("Enter 16 digits.")
        return number

    def clean_expiry(self):
        value = self.cleaned_data["expiry"]
        match = re.fullmatch(r"(0[1-9]|1[0-2])(?:/| / )([0-9]{2})", value)
        if not match:
            raise forms.ValidationError("Enter the expiry date as MM/YY.")
        today = timezone.localtime(clock.now())
        if (2000 + int(match[2]), int(match[1])) < (today.year, today.month):
            raise forms.ValidationError("This card has expired.")
        return value

    def clean_cvc(self):
        cvc = self.cleaned_data["cvc"]
        if not re.fullmatch(r"[0-9]{3}", cvc):
            raise forms.ValidationError("Enter 3 digits.")
        return cvc

    @property
    def last4(self):
        return self.cleaned_data["card_number"][-4:]
