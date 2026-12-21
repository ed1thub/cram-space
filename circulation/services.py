from django.core.exceptions import PermissionDenied
from django.db import transaction

from accounts.roles import STAFF, application_role

from . import clock
from .models import BookCopy, BookHold, BookLoan, CirculationEvent


class CirculationError(ValueError):
    pass


def require_role(user, role):
    if not user.is_active or application_role(user) != role:
        raise PermissionDenied


@transaction.atomic
def set_copy_unavailable(copy_id, staff, unavailable):
    require_role(staff, STAFF)
    copy = BookCopy.objects.get(pk=copy_id)
    if (
        copy.status not in (BookCopy.Status.AVAILABLE, BookCopy.Status.UNAVAILABLE)
        or copy.holds.filter(status=BookHold.Status.READY).exists()
        or copy.loans.filter(returned_at__isnull=True).exists()
    ):
        raise CirculationError("Only an unencumbered copy can change availability.")
    status = BookCopy.Status.UNAVAILABLE if unavailable else BookCopy.Status.AVAILABLE
    if copy.status != status:
        copy.status = status
        copy.save(update_fields=["status"])
        CirculationEvent.objects.create(
            kind=CirculationEvent.Kind.COPY_STATUS, at=clock.now(), actor=staff, copy=copy, reason=status
        )
    return copy

