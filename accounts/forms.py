from django import forms
from django.contrib.auth.forms import AuthenticationForm, BaseUserCreationForm
from django.contrib.auth.models import User
from django.core.validators import RegexValidator
from django.db import transaction

from .models import MemberProfile


def name_field(label, autocomplete):
    return forms.CharField(label=label, max_length=150,
                           widget=forms.TextInput(attrs={"autocomplete": autocomplete}))


class ContactFields(forms.Form):
    address = forms.CharField(
        max_length=255, help_text="We use this to contact you about borrowed books.",
        widget=forms.Textarea(attrs={"rows": 3, "autocomplete": "street-address"}),
    )
    phone = forms.CharField(
        label="Phone number (optional)", max_length=20, required=False,
        validators=[RegexValidator(r"^\+?[0-9 ()-]{8,19}$", "Enter a phone number, for example 0400 000 000.")],
        widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}),
    )


class SignUpForm(ContactFields, BaseUserCreationForm):
    email_taken = "An account already uses this email. Log in instead."

    first_name = name_field("First name", "given-name")
    last_name = name_field("Last name", "family-name")
    # Django's login field stops at 150 characters.
    email = forms.EmailField(max_length=150, widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    field_order = ["first_name", "last_name", "email", "address", "phone", "password1", "password2"]

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].help_text = "At least 8 characters, and not a common or all-number password."
        self.fields["password2"].label = "Confirm password"
        self.fields["password2"].help_text = ""

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(self.email_taken)
        return email


class LoginForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "That member number or email and password do not match. The password is case-sensitive.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Member number or email"


class ProfileForm(ContactFields):
    """Address and phone. Names are asked for only until the account has both."""

    def __init__(self, user, data=None):
        self.user = user
        profile = MemberProfile.objects.filter(user=user).first() or MemberProfile()
        super().__init__(data, initial={"address": profile.address, "phone": profile.phone,
                                        "first_name": user.first_name, "last_name": user.last_name})
        if not (user.first_name and user.last_name):
            self.fields["first_name"] = name_field("First name", "given-name")
            self.fields["last_name"] = name_field("Last name", "family-name")
            self.order_fields(["first_name", "last_name"])

    def save(self):
        with transaction.atomic():
            if "first_name" in self.fields:
                self.user.first_name = self.cleaned_data["first_name"]
                self.user.last_name = self.cleaned_data["last_name"]
                self.user.save(update_fields=["first_name", "last_name"])
            MemberProfile.objects.update_or_create(user=self.user, defaults={
                "address": self.cleaned_data["address"], "phone": self.cleaned_data["phone"],
            })
