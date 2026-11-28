from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.views import (
    DepartmentViewSet,
    DesignationViewSet,
    LoginView,
    NotificationViewSet,
    ProfileView,
    RegisterView,
    UserManagementViewSet,
)

router = DefaultRouter()
router.register("accounts/users", UserManagementViewSet, basename="users")
router.register("organization/departments", DepartmentViewSet, basename="departments")
router.register("organization/designations", DesignationViewSet, basename="designations")
router.register("notifications", NotificationViewSet, basename="notifications")

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("accounts/profile/", ProfileView.as_view(), name="accounts-profile"),
    path("", include(router.urls)),
]
