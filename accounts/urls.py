from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
from .forms import LoginForm

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="accounts/login.html",
            authentication_form=LoginForm,
        ),
        name="login",
    ),

    path("signup/", views.SignUpView.as_view(), name="signup"),

    path("welcome/", views.welcome, name="welcome"),
    path("account/", views.account, name="account"),

    path(
        "logout/",
        auth_views.LogoutView.as_view(),
        name="logout",
    ),

    path(
        "member/dashboard/",
        views.member_dashboard,
        name="member_dashboard",
    ),

    path(
        "staff/dashboard/",
        views.staff_dashboard,
        name="staff_dashboard",
    ),
]