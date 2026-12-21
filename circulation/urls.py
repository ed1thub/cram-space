from django.urls import path

from . import views

app_name = "circulation"

urlpatterns = [
    path("", views.catalogue, name="catalogue"),
    path("my-library/", views.my_library, name="my-library"),
    path("staff/", views.staff_workspace, name="staff-workspace"),
    path("staff/titles/add/", views.inventory_form, {"kind": "title"}, name="staff-title-add"),
    path("staff/titles/<int:pk>/edit/", views.inventory_form, {"kind": "title"}, name="staff-title-edit"),
    path("staff/copies/add/", views.inventory_form, {"kind": "copy"}, name="staff-copy-add"),
    path("staff/copies/<int:pk>/edit/", views.inventory_form, {"kind": "copy"}, name="staff-copy-edit"),
    path("staff/copies/<int:pk>/status/", views.staff_copy_status, name="staff-copy-status"),
]

