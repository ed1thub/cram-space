from django import forms

from .models import BookCopy, BookTitle, CAMPUS_CHOICES


class CatalogueForm(forms.Form):
    q = forms.CharField(label="Title, author or subject", required=False, max_length=200)
    campus = forms.ChoiceField(label="Library", choices=CAMPUS_CHOICES)


class TitleForm(forms.ModelForm):
    class Meta:
        model = BookTitle
        fields = ("catalogue_code", "title", "author", "subject", "isbn")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields.pop("catalogue_code")


class CopyForm(forms.ModelForm):
    class Meta:
        model = BookCopy
        fields = ("code", "title", "campus", "location")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            for name in ("code", "title", "campus"):
                self.fields.pop(name)

