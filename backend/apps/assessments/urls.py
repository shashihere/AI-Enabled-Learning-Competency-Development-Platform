from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.assessments.views import (
    AssessmentViewSet,
    DocumentUploadView,
    ExtractTopicsView,
    GenerateQuestionsView,
    LearningDocumentViewSet,
    QuestionBankViewSet,
    QuestionViewSet,
    RegenerateQuestionView,
)

router = DefaultRouter()
router.register("documents", LearningDocumentViewSet, basename="documents")
router.register("question-banks", QuestionBankViewSet, basename="question-banks")
router.register("questions", QuestionViewSet, basename="questions")
router.register("assessments", AssessmentViewSet, basename="assessments")

urlpatterns = [
    path("documents/upload/", DocumentUploadView.as_view(), name="documents-upload"),
    path("ai/extract-topics/", ExtractTopicsView.as_view(), name="ai-extract-topics"),
    path("ai/generate-questions/", GenerateQuestionsView.as_view(), name="ai-generate-questions"),
    path("ai/regenerate-question/", RegenerateQuestionView.as_view(), name="ai-regenerate-question"),
    path("", include(router.urls)),
]
