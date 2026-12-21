from django.conf import settings
from django.utils import timezone

from config import t19_demo


def database_path():
    return str(settings.DATABASES["default"]["NAME"])


def now():
    if database_path() == str(t19_demo.DEMO_DATABASE):
        instant = t19_demo.read_clock()
        if timezone.is_naive(instant):
            raise ValueError("The isolated demo clock must include a time zone.")
        return instant
    return timezone.now()

