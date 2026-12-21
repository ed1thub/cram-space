from django.contrib import admin
from django.urls import include, path
from accounts import views
from rooms.api import AvailabilityView

urlpatterns = [
    path("", views.home, name="home"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("rooms/", include("rooms.urls")),
    path("bookings/", include("bookings.urls")),
    path("library/", include("circulation.urls")),
    path("api/availability/", AvailabilityView.as_view(), name="availability-api"),
]
