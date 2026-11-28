from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.competencies.views import (
    CompetencyCategoryViewSet,
    CompetencyGapsView,
    CompetencyProgressView,
    CompetencyViewSet,
    DashboardAnalyticsView,
    DepartmentAnalyticsView,
    MyCompetencyProfileView,
    ReportsView,
    RoleCompetencyViewSet,
    StartBaselineAssessmentView,
)

router = DefaultRouter()
router.register("competencies/categories", CompetencyCategoryViewSet, basename="competency-categories")
router.register("competencies/roles", RoleCompetencyViewSet, basename="role-competencies")
router.register("competencies", CompetencyViewSet, basename="competencies")

urlpatterns = [
    path("competencies/my-profile/", MyCompetencyProfileView.as_view(), name="competencies-my-profile"),
    path("competencies/gaps/", CompetencyGapsView.as_view(), name="competencies-gaps"),
    path("competencies/progress/", CompetencyProgressView.as_view(), name="competencies-progress"),
    path("competencies/baseline/", StartBaselineAssessmentView.as_view(), name="competencies-baseline"),
    path("analytics/dashboard/", DashboardAnalyticsView.as_view(), name="analytics-dashboard"),
    path("analytics/departments/", DepartmentAnalyticsView.as_view(), name="analytics-departments"),
    path("analytics/reports/", ReportsView.as_view(), name="analytics-reports"),
    path("", include(router.urls)),
]
