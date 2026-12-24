from django.urls import path

from . import views

app_name = "circulation"

urlpatterns = [
    path("", views.catalogue, name="catalogue"),
    path("suggestions/", views.catalogue_suggestions, name="catalogue-suggestions"),
    path("my-library/", views.my_library, name="my-library"),
    path("session/<int:booking_id>/", views.linked_pickup, name="linked-pickup"),
    path("titles/<int:pk>/request/", views.request_hold, name="request-hold"),
    path("holds/<int:pk>/cancel/", views.cancel_hold, name="cancel-hold"),
    path("loans/<int:pk>/renew/", views.renew_loan, name="renew-loan"),
    path("staff/holds/<int:pk>/ready/", views.staff_ready, name="staff-ready"),
    path("staff/checkout/", views.staff_checkout, name="staff-checkout"),
    path("staff/loans/<int:pk>/return/", views.staff_return, name="staff-return"),
    path("staff/expire/", views.staff_expire, name="staff-expire"),
    path("staff/suggestions/", views.staff_suggestions, name="staff-suggestions"),
    path("staff/", views.staff_workspace, name="staff-workspace"),
    path("staff/titles/add/", views.inventory_form, {"kind": "title"}, name="staff-title-add"),
    path("staff/titles/<int:pk>/copies/add/", views.add_title_copies, name="staff-title-copies-add"),
    path("staff/titles/<int:pk>/edit/", views.inventory_form, {"kind": "title"}, name="staff-title-edit"),
    path("staff/copies/add/", views.inventory_form, {"kind": "copy"}, name="staff-copy-add"),
    path("staff/copies/<int:pk>/edit/", views.inventory_form, {"kind": "copy"}, name="staff-copy-edit"),
    path("staff/copies/<int:pk>/status/", views.staff_copy_status, name="staff-copy-status"),
]
