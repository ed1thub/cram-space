from django.urls import path

from . import views

app_name = "rooms"

urlpatterns = [
    path("search/", views.room_search, name="search"),
]
