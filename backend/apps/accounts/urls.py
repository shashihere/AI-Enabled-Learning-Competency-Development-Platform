from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.views import (
    LoginView,
    PasswordResetView,
    ProfileView,
    RegisterView,
    UserManagementViewSet,
)

router = DefaultRouter()
router.register("accounts/users", UserManagementViewSet, basename="users")

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/change-password/", PasswordResetView.as_view(), name="auth-change-password"),
    path("accounts/profile/", ProfileView.as_view(), name="accounts-profile"),
    path("", include(router.urls)),
]
