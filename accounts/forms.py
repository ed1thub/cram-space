from django import forms
from django.contrib.auth.forms import AuthenticationForm, BaseUserCreationForm
from django.contrib.auth.models import User
from django.core.validators import RegexValidator
from django.db import transaction

from .emails import canonical_email
from .models import MemberProfile


def name_field(label, autocomplete):
    return forms.CharField(label=label, max_length=150,
                           widget=forms.TextInput(attrs={"autocomplete": autocomplete}))


class ContactFields(forms.Form):
    email_taken = "Another account already uses this email."
    member_pk = None

    # Django's login field stops at 150 characters.
    email = forms.EmailField(max_length=150, widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    address = forms.CharField(
        max_length=255, help_text="We use this to contact you about borrowed books.",
        widget=forms.Textarea(attrs={"rows": 3, "autocomplete": "street-address"}),
    )
    phone = forms.CharField(
        label="Phone number (optional)", max_length=20, required=False,
        validators=[RegexValidator(r"^\+?(?:[ ()-]*[0-9]){8,15}[ ()-]*$", "Enter a phone number, for example 0400 000 000.")],
        widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}),
    )

    def email_used(self, email):
        return User.objects.filter(email__iexact=email).exclude(pk=self.member_pk).exists()

    def clean_email(self):
        email = canonical_email(self.cleaned_data["email"])
        if self.email_used(email):
            raise forms.ValidationError(self.email_taken)
        return email


class SignUpForm(ContactFields, BaseUserCreationForm):
    email_taken = "An account already uses this email. Log in instead."

    first_name = name_field("First name", "given-name")
    last_name = name_field("Last name", "family-name")
    field_order = ["first_name", "last_name", "email", "address", "phone", "password1", "password2"]

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].help_text = "At least 8 characters, and not a common or all-number password."
        self.fields["password2"].label = "Confirm password"
        self.fields["password2"].help_text = ""


class LoginForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "That member number or email and password do not match. The password is case-sensitive.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Member number or email"


class ProfileForm(ContactFields):
    """Email, address and phone. Names are asked for only until the account has both."""

    current_password = forms.CharField(
        label="Current password", required=False, strip=False, help_text="Needed only to change your email.",
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def __init__(self, user, data=None):
        self.user = user
        self.member_pk = user.pk
        profile = MemberProfile.objects.filter(user=user).first() or MemberProfile()
        super().__init__(data, initial={"address": profile.address, "phone": profile.phone, "email": user.email,
                                        "first_name": user.first_name, "last_name": user.last_name})
        if not (user.first_name and user.last_name):
            self.fields["first_name"] = name_field("First name", "given-name")
            self.fields["last_name"] = name_field("Last name", "family-name")
            self.order_fields(["first_name", "last_name"])

    def clean(self):
        data = super().clean()
        self.new_email = data.get("email") if data.get("email") != canonical_email(self.user.email) else None
        if self.new_email and not self.user.check_password(data["current_password"]):
            self.add_error("current_password", "Enter your current password to change your email.")
        return data

    def save(self):
        with transaction.atomic():
            if self.new_email:
                self.user.email = self.new_email
                self.user.save(update_fields=["email"])
            if "first_name" in self.fields:
                self.user.first_name = self.cleaned_data["first_name"]
                self.user.last_name = self.cleaned_data["last_name"]
                self.user.save(update_fields=["first_name", "last_name"])
            MemberProfile.objects.update_or_create(user=self.user, defaults={
                "address": self.cleaned_data["address"], "phone": self.cleaned_data["phone"],
            })
