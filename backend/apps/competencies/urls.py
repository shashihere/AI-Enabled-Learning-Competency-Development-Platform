from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.competencies.views import (
    CompetencyCategoryViewSet,
    CompetencyGapsView,
    CompetencyProgressView,
    CompetencyViewSet,
    MyCompetencyProfileView,
    RoleCompetencyViewSet,
    StartBaselineAssessmentView,
)

router = DefaultRouter()
router.register("categories", CompetencyCategoryViewSet, basename="competency-categories")
router.register("roles", RoleCompetencyViewSet, basename="role-competencies")
router.register("", CompetencyViewSet, basename="competencies")

urlpatterns = [
    path("my-profile/", MyCompetencyProfileView.as_view(), name="competencies-my-profile"),
    path("gaps/", CompetencyGapsView.as_view(), name="competencies-gaps"),
    path("progress/", CompetencyProgressView.as_view(), name="competencies-progress"),
    path("baseline/", StartBaselineAssessmentView.as_view(), name="competencies-baseline"),
    path("", include(router.urls)),
]
