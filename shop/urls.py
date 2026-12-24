from django.urls import path

from . import views

app_name = "shop"

urlpatterns = [
    path("", views.shop_list, name="list"),
    path("items/<int:pk>/checkout/", views.checkout, name="checkout"),
    path("orders/<int:pk>/", views.receipt, name="receipt"),
    path("orders/", views.my_orders, name="my-orders"),
    path("orders/<int:pk>/refund/", views.refund, name="refund"),
    path("staff/", views.staff, name="staff"),
    path("staff/orders/<int:pk>/collect/", views.staff_collect, name="staff-collect"),
    path("staff/orders/<int:pk>/refund/", views.staff_refund, name="staff-refund"),
    path("staff/<int:pk>/", views.staff_item, name="staff-item"),
]
