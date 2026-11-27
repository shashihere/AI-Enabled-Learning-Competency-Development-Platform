from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.assessments.views import AssessmentViewSet, QuestionBankViewSet, QuestionViewSet

router = DefaultRouter()
router.register("question-banks", QuestionBankViewSet, basename="question-banks")
router.register("questions", QuestionViewSet, basename="questions")
router.register("assessments", AssessmentViewSet, basename="assessments")

urlpatterns = [
    path("", include(router.urls)),
]
