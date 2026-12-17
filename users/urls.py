"""URL routes for the users app."""

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from users.views import LoginView, UserRegisterView

urlpatterns = [
    path("users/register", UserRegisterView.as_view(), name="user-register"),
    path("auth/login", LoginView.as_view(), name="auth-login"),
    path("auth/refresh", TokenRefreshView.as_view(), name="auth-refresh"),
]
