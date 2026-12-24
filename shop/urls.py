from django.urls import path

from . import views

app_name = "shop"

urlpatterns = [
    path("staff/", views.staff, name="staff"),
    path("staff/<int:pk>/", views.staff_item, name="staff-item"),
]
