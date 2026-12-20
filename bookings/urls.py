from django.urls import path

from . import views


app_name = "bookings"

urlpatterns = [
    path("", views.booking_history, name="history"),
    path("confirm/", views.confirm_type_booking, name="confirm-type"),
    path("slots/<int:slot_id>/reserve/", views.reserve_slot, name="reserve"),
    path("slots/<int:slot_id>/claim/", views.claim_slot, name="claim"),
    path("staff/<int:booking_id>/release/", views.staff_release_booking, name="staff-release"),
    path("<int:booking_id>/", views.booking_detail, name="detail"),
    path("<int:booking_id>/focus/", views.focus_booking, name="focus"),
    path("<int:booking_id>/cancel/", views.cancel_booking, name="cancel"),
    path("<int:booking_id>/check-in/", views.check_in_booking, name="check-in"),
]
