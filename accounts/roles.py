from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


MEMBER = "Member"
STAFF = "Staff"


def application_role(user):
    if not user.is_authenticated:
        return None

    roles = {group.name for group in user.groups.all()}
    if roles == {MEMBER}:
        return MEMBER
    if roles == {STAFF}:
        return STAFF
    return None


def is_member(user):
    return application_role(user) == MEMBER


def visitor_or_member(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if request.user.is_authenticated and not is_member(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapped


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
