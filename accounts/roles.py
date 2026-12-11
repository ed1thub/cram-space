from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


STUDENT = "Student"
STAFF = "Staff"


def application_role(user):
    if not user.is_authenticated:
        return None

    roles = set(user.groups.values_list("name", flat=True))
    if roles == {STUDENT}:
        return STUDENT
    if roles == {STAFF}:
        return STAFF
    return None


def is_student(user):
    return application_role(user) == STUDENT


def role_required(role):
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if application_role(request.user) != role:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapped

    return decorator
