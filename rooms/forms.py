from datetime import UTC, timedelta

from django import forms
from django.utils import timezone

from .models import Room, Slot


class ScheduleDateForm(forms.Form):
    date = forms.DateField(
        label="Date",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )


class RoomSearchForm(ScheduleDateForm):
    min_capacity = forms.IntegerField(label="Minimum capacity", min_value=1)


class RoomForm(forms.ModelForm):
    capacity = forms.IntegerField(min_value=1)

    class Meta:
        model = Room
        fields = ("name", "location", "capacity")


class RoomChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, room):
        return f"{room.name} · {room.location}"


class SlotCreateForm(forms.ModelForm):
    room = RoomChoiceField(queryset=Room.objects.order_by("name", "location", "pk"))

    class Meta:
        model = Slot
        fields = ("room", "starts_at")
        widgets = {"starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"})}
        labels = {"starts_at": "Start (Melbourne time)"}
        help_texts = {"starts_at": "Choose a future start on the hour. Slots last 60 minutes."}

    def clean_starts_at(self):
        start = self.cleaned_data["starts_at"]
        if start <= timezone.now():
            raise forms.ValidationError("Choose a start time in the future.")
        try:
            self.instance.ends_at = start.astimezone(UTC) + timedelta(hours=1)
        except OverflowError:
            raise forms.ValidationError("Choose an earlier start time.")
        return start
