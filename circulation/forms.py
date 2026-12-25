from uuid import uuid4

from django import forms

from .models import BookCopy, BookTitle, CAMPUS_CHOICES


class CatalogueForm(forms.Form):
    q = forms.CharField(
        label="Title, author or subject", required=False, max_length=200,
        widget=forms.TextInput(attrs={"autocomplete": "off", "role": "combobox", "aria-autocomplete": "list",
                                      "aria-expanded": "false", "aria-controls": "catalogue-options"}),
    )
    campus = forms.ChoiceField(label="Library", choices=CAMPUS_CHOICES)


class TitleForm(forms.ModelForm):
    field_order = ("title", "author", "subject", "isbn", "catalogue_code")
    registration_token = forms.UUIDField(widget=forms.HiddenInput, initial=uuid4)

    class Meta:
        model = BookTitle
        fields = ("catalogue_code", "title", "author", "subject", "isbn")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["isbn"].label = "ISBN (optional)"
        self.fields["isbn"].help_text = "The ISBN-10 or ISBN-13 edition identifier, if known."
        if self.instance.pk:
            self.fields.pop("catalogue_code")
            self.fields.pop("registration_token")
        else:
            self.fields["catalogue_code"].required = False
            self.fields["catalogue_code"].label = "Book reference (optional)"
            self.fields["catalogue_code"].help_text = "Leave blank to assign a unique book reference automatically."

    def clean(self):
        data = super().clean()
        if not self.instance.pk and not data.get("catalogue_code") and data.get("registration_token"):
            data["catalogue_code"] = f"BOOK-{data['registration_token'].hex.upper()}"
        return data

    def clean_isbn(self):
        isbn = self.valid_isbn()
        if isbn and "isbn" in self.changed_data:
            # An ISBN-10 and its 978 ISBN-13 share nine digits and identify the same edition.
            body = isbn[:9] if len(isbn) == 10 else isbn[3:12]
            pattern = f"^{isbn}$" if isbn.startswith("979") and len(isbn) == 13 else f"^(978)?{body}[0-9X]$"
            other = BookTitle.objects.exclude(pk=self.instance.pk).filter(isbn__regex=pattern).first()
            if other:
                raise forms.ValidationError(f"This ISBN is already used by {other.title}.")
        return isbn

    def valid_isbn(self):
        isbn = self.cleaned_data["isbn"]
        if not isbn:
            return isbn
        digits = isbn.replace("-", "").replace(" ", "").upper()
        if len(digits) == 10 and digits[:9].isascii() and digits[:9].isdigit() and digits[-1] in "0123456789X":
            check = 10 if digits[-1] == "X" else int(digits[-1])
            if (sum((10 - i) * int(digit) for i, digit in enumerate(digits[:9])) + check) % 11 == 0:
                return digits
        if len(digits) == 13 and digits.startswith(("978", "979")) and digits.isascii() and digits.isdigit():
            if sum((1 if i % 2 == 0 else 3) * int(digit) for i, digit in enumerate(digits)) % 10 == 0:
                return digits
        raise forms.ValidationError("Enter a valid ISBN-10 or ISBN-13 checksum, or leave it blank.")


class CopyForm(forms.ModelForm):
    class Meta:
        model = BookCopy
        fields = ("code", "title", "campus", "location")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.fields["title"].label = "Book"
            self.fields["code"].label = "Inventory code on the physical copy"
        if self.instance.pk:
            for name in ("code", "title", "campus"):
                self.fields.pop(name)

    def clean_code(self):
        code = self.cleaned_data["code"].upper()
        if BookCopy.objects.filter(code__iexact=code).exists():
            raise forms.ValidationError("This code is already registered.")
        return code


class HoldRequestForm(forms.Form):
    campus = forms.ChoiceField(choices=CAMPUS_CHOICES)
    request_token = forms.UUIDField(widget=forms.HiddenInput)


class ReadyForm(forms.Form):
    copy = forms.ModelChoiceField(queryset=BookCopy.objects.none(), label="Physical copy in custody")

    def __init__(self, *args, hold, **kwargs):
        super().__init__(*args, **kwargs)
        copies = BookCopy.objects.filter(title=hold.title, campus=hold.campus)
        self.fields["copy"].queryset = copies if self.is_bound else copies.filter(status=BookCopy.Status.AVAILABLE)


class CheckoutForm(forms.Form):
    student = forms.CharField(max_length=254, label="Member number or email")
    copy_code = forms.CharField(max_length=40, label="Physical inventory code")
    hold_id = forms.IntegerField(min_value=1, required=False, widget=forms.HiddenInput)
    confirmation_token = forms.UUIDField(widget=forms.HiddenInput)




class LinkedPickupForm(forms.Form):
    title = forms.ModelChoiceField(queryset=BookTitle.objects.none(), label="Book title")
    consent = forms.BooleanField(label="Link this pickup to my room reservation and its expiry")
    request_token = forms.UUIDField(widget=forms.HiddenInput)

    def __init__(self, *args, campus, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].queryset = BookTitle.objects.filter(copies__campus=campus).distinct().order_by("title", "catalogue_code")



class CopyBatchForm(forms.Form):
    quantity = forms.IntegerField(
        label="Number of physical copies", min_value=0, max_value=1000, required=False, initial=0,
        help_text="Each copy receives its own inventory code.",
    )
    campus = forms.ChoiceField(label="Library", choices=(("", "Choose a library"), *CAMPUS_CHOICES), required=False)
    location = forms.CharField(label="Shelf location", max_length=150, required=False)
    registration_token = forms.UUIDField(widget=forms.HiddenInput)

    def __init__(self, *args, optional=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not optional:
            self.fields["quantity"].required = True
            self.fields["quantity"].initial = 1
            self.fields["registration_token"].initial = uuid4
        else:
            self.fields.pop("registration_token")
        self.optional = optional

    def clean(self):
        data = super().clean()
        quantity = data.get("quantity") or 0
        if quantity:
            for field in ("campus", "location"):
                if not data.get(field):
                    self.add_error(field, "Required when adding copies.")
        elif "quantity" not in self.errors and (not self.optional or data.get("campus") or data.get("location")):
            self.add_error("quantity", "Enter the number of copies to add.")
        return data
