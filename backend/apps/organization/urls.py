from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.organization.views import DepartmentViewSet, DesignationViewSet

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="departments")
router.register("designations", DesignationViewSet, basename="designations")

urlpatterns = [
    path("", include(router.urls)),
]
