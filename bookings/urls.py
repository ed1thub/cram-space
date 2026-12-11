from django.urls import path

from . import views


app_name = "bookings"

urlpatterns = [
    path("", views.booking_history, name="history"),
    path("slots/<int:slot_id>/reserve/", views.reserve_slot, name="reserve"),
    path("<int:booking_id>/", views.booking_detail, name="detail"),
    path("<int:booking_id>/cancel/", views.cancel_booking, name="cancel"),
    path("<int:booking_id>/check-in/", views.check_in_booking, name="check-in"),
]
