from django import template
from django.utils.formats import date_format
from django.utils.timezone import localtime


register = template.Library()


@register.filter
def slot_time(value, style="time"):
    local = localtime(value)
    # Using the aware value preserves the offset of each repeated wall-clock hour.
    clock = f"{date_format(local, 'g:i A')} {local.tzname()}"
    if style == "date":
        return f"{date_format(local, 'D j M Y')}, {clock}"
    return clock
