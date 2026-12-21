from datetime import UTC, timedelta

from django.utils import timezone

from bookings.models import Booking, CHECK_IN_WINDOW
from rooms.library_policy import library_timezone

LOAN_DAYS = 14
MAX_ACTIVE_LOANS = 5
MAX_RENEWALS = 1
READY_WINDOW = timedelta(hours=48)
LINK_WINDOW = timedelta(hours=24)


def loan_due_at(at, campus, days=LOAN_DAYS):
    if timezone.is_naive(at):
        raise ValueError("Circulation times must include a time zone.")
    return at.astimezone(library_timezone(campus)) + timedelta(days=days)


def renewal_due_at(due_at, campus):
    return loan_due_at(due_at, campus)


def session_window(booking, at):
    if timezone.is_naive(at):
        raise ValueError("Circulation times must include a time zone.")
    at = at.astimezone(UTC)
    start = booking.slot.starts_at.astimezone(UTC)
    end = booking.slot.ends_at.astimezone(UTC)
    return (
        start - LINK_WINDOW <= at < end
        and (
            booking.status == Booking.Status.CHECKED_IN
            or (booking.status == Booking.Status.RESERVED and at < start + CHECK_IN_WINDOW)
        )
    )

