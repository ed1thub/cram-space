from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache

from .roles import STAFF, STUDENT, application_role, role_required


@login_required
def home(request):
    role = application_role(request.user)
    if role == STAFF:
        return redirect("staff_dashboard")
    if role == STUDENT:
        return redirect("student_dashboard")
    raise PermissionDenied


@never_cache
@role_required(STUDENT)
def student_dashboard(request):
    return render(request, "accounts/student_dashboard.html")


@never_cache
@role_required(STAFF)
def staff_dashboard(request):
    from rooms.views import staff_schedule

    return staff_schedule(request)
