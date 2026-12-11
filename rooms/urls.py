from django.urls import path

from . import views

app_name = "rooms"

urlpatterns = [
    path("search/", views.room_search, name="search"),
    path("staff/", views.staff_schedule, name="staff-schedule"),
    path("staff/rooms/add/", views.staff_room_form, name="staff-room-add"),
    path("staff/rooms/<int:room_id>/edit/", views.staff_room_form, name="staff-room-edit"),
    path("staff/slots/add/", views.staff_slot_create, name="staff-slot-add"),
    path("staff/slots/<int:slot_id>/status/", views.staff_slot_status, name="staff-slot-status"),
]
