from datetime import UTC, datetime, timedelta

from django import forms
from django.utils import timezone

from .library_policy import CAMPUS_NAMES, CLOSING_HOUR, FIRST_SLOT_HOUR, is_library_slot, library_day_bounds, library_room_capacity, library_timezone
from .models import Room, Slot


class CampusScheduleForm(forms.Form):
    campus = forms.ChoiceField(
        label="Library", choices=[(code, f"{name} Library") for code, name in CAMPUS_NAMES.items()],
        required=False, initial="M",
    )
    date = forms.DateField(
        label="Date",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )

    def clean_campus(self):
        return self.cleaned_data["campus"] or "M"

    def clean_date(self):
        day = self.cleaned_data["date"]
        opens, closes = library_day_bounds(day, self.cleaned_data.get("campus", "M"))
        try:
            opens.astimezone(UTC)
            closes.astimezone(UTC)
        except OverflowError:
            raise forms.ValidationError("Choose a date within the library schedule.", code="invalid")
        return day


class PartySizeForm(forms.Form):
    party_size = forms.IntegerField(
        label="Party size", min_value=1, max_value=6,
        widget=forms.Select(choices=[(size, f"{size} {'person' if size == 1 else 'people'}") for size in range(1, 7)]),
    )

    def __init__(self, data=None, *args, **kwargs):
        self.legacy_party_size = None
        if data is not None and "min_capacity" in data:
            if "party_size" in data:
                self.legacy_party_size = data["min_capacity"]
            else:
                data = data.copy()
                data["party_size"] = data["min_capacity"]
        super().__init__(data, *args, **kwargs)

    def clean_party_size(self):
        party_size = self.cleaned_data["party_size"]
        if self.legacy_party_size is not None:
            legacy_value = self.fields["party_size"].clean(self.legacy_party_size)
            if legacy_value != party_size:
                raise forms.ValidationError("The two party size values must agree.")
        return party_size


class RoomSearchForm(CampusScheduleForm, PartySizeForm):
    field_order = ["campus", "date", "party_size", "start_hour"]
    start_hour = forms.TypedChoiceField(
        label="Start time", required=False, coerce=int, empty_value=None,
        choices=[("", "All day")] + [
            (hour, f"{hour % 12 or 12}:00 {'AM' if hour < 12 else 'PM'}")
            for hour in range(FIRST_SLOT_HOUR, CLOSING_HOUR)
        ],
    )


class RoomForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ("library_code", "name", "location")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["library_code"].required = not self.instance.pk
        self.fields["library_code"].disabled = bool(self.instance.pk)

    def clean_library_code(self):
        code = self.cleaned_data["library_code"]
        if code:
            capacity = library_room_capacity(code)
            if capacity is None:
                raise forms.ValidationError("Use a library code from ML-01–ML-20 or SL-01–SL-20.")
            self.instance.capacity = capacity
        return code


class RoomChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, room):
        return f"{room.display_name} · {room.location}"


class SlotCreateForm(forms.ModelForm):
    room = RoomChoiceField(queryset=Room.objects.exclude(library_code__isnull=True).order_by("library_code"))
    starts_at = forms.CharField(
        label="Start (library local time)",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}),
        help_text="Choose a future start on the hour from 9:00 am to 5:00 pm.",
    )

    class Meta:
        model = Slot
        fields = ("room", "starts_at")

    def clean_starts_at(self):
        try:
            start = datetime.fromisoformat(self.cleaned_data["starts_at"])
        except ValueError:
            raise forms.ValidationError("Enter a valid start date and time.")
        if timezone.is_aware(start):
            raise forms.ValidationError("Enter the start in library local time.")
        room = self.cleaned_data.get("room")
        if room is None:
            return None
        start = start.replace(tzinfo=library_timezone(room.library_campus))
        if start <= timezone.now():
            raise forms.ValidationError("Choose a start time in the future.")
        self.instance.room = room
        self.instance.starts_at = start
        self.instance.ends_at = start.astimezone(UTC) + timedelta(hours=1)
        if not is_library_slot(self.instance):
            raise forms.ValidationError("Choose an hourly start from 9:00 am to 5:00 pm.")
        return start
