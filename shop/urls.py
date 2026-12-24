from django.urls import path

from . import views

app_name = "shop"

urlpatterns = [
    path("", views.shop_list, name="list"),
    path("items/<int:pk>/checkout/", views.checkout, name="checkout"),
    path("orders/<int:pk>/", views.receipt, name="receipt"),
    path("staff/", views.staff, name="staff"),
    path("staff/<int:pk>/", views.staff_item, name="staff-item"),
]
