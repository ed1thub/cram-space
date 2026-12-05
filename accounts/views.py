from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


@login_required
def home(request):
    roles = set(
        request.user.groups.values_list("name", flat=True)
    )

    if roles == {"Staff"}:
        return redirect("staff_dashboard")

    if roles == {"Student"}:
        return redirect("student_dashboard")

    raise PermissionDenied


@login_required
def student_dashboard(request):
    if set(request.user.groups.values_list("name", flat=True)) != {"Student"}:
        raise PermissionDenied

    return render(request, "accounts/student_dashboard.html")


@login_required
def staff_dashboard(request):
    if set(request.user.groups.values_list("name", flat=True)) != {"Staff"}:
        raise PermissionDenied

    return render(request, "accounts/staff_dashboard.html")