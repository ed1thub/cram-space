from django.contrib import admin
from django.urls import include, path
from accounts import views

urlpatterns = [
    path("", views.home, name="home"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("rooms/", include("rooms.urls")),
]
