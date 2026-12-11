from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render

from .roles import STAFF, STUDENT, application_role, role_required


@login_required
def home(request):
    role = application_role(request.user)
    if role == STAFF:
        return redirect("staff_dashboard")
    if role == STUDENT:
        return redirect("student_dashboard")
    raise PermissionDenied


@role_required(STUDENT)
def student_dashboard(request):
    return render(request, "accounts/student_dashboard.html")


@role_required(STAFF)
def staff_dashboard(request):
    return render(request, "accounts/staff_dashboard.html")
