from django import forms

from rooms.forms import RoomSearchForm
from rooms.library_policy import CLOSING_HOUR, FIRST_SLOT_HOUR, ROOM_CAPACITIES


class RoomTypeBookingForm(RoomSearchForm):
    start_hour = forms.TypedChoiceField(
        choices=[(hour, str(hour)) for hour in range(FIRST_SLOT_HOUR, CLOSING_HOUR)],
        coerce=int,
    )
    room_type = forms.ChoiceField(choices=[(kind, kind.title()) for kind in ROOM_CAPACITIES])
    action = forms.ChoiceField(choices=[("reserve", "Reserve"), ("claim", "Claim")])
    confirmation_token = forms.UUIDField(required=False, widget=forms.HiddenInput)


class ReleaseBookingForm(forms.Form):
    vacancy_confirmed = forms.BooleanField(label="Confirm the room is vacant")
    reason = forms.CharField(label="No-show reason", max_length=500, widget=forms.Textarea(attrs={"rows": 3}))

    def clean_vacancy_confirmed(self):
        if self.data.get(self.add_prefix("vacancy_confirmed")) != "on":
            raise forms.ValidationError("Confirm the room is vacant.")
        return True
