from django import forms


class ReleaseBookingForm(forms.Form):
    vacancy_confirmed = forms.BooleanField(label="Confirm the room is vacant")
    reason = forms.CharField(label="No-show reason", widget=forms.Textarea(attrs={"rows": 3}))

    def clean_vacancy_confirmed(self):
        if self.data.get(self.add_prefix("vacancy_confirmed")) != "on":
            raise forms.ValidationError("Confirm the room is vacant.")
        return True
