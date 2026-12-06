from django import forms


class RoomSearchForm(forms.Form):
    date = forms.DateField(
        label="Date",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )
    min_capacity = forms.IntegerField(label="Minimum capacity", min_value=1)
