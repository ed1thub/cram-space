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

    class Meta:
        model = BookTitle
        fields = ("catalogue_code", "title", "author", "subject", "isbn")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["isbn"].label = "ISBN (optional)"
        self.fields["isbn"].help_text = "The ISBN-10 or ISBN-13 edition identifier, if known."
        if self.instance.pk:
            self.fields.pop("catalogue_code")
        else:
            self.fields["catalogue_code"].required = False
            self.fields["catalogue_code"].label = "Book reference (optional)"
            self.fields["catalogue_code"].help_text = "Leave blank to assign a unique book reference automatically."

    def clean_catalogue_code(self):
        return self.cleaned_data["catalogue_code"] or f"BOOK-{uuid4().hex[:16].upper()}"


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
    student = forms.CharField(max_length=150, label="Student username")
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
