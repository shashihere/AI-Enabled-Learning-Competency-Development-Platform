from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.documents.views import (
    DocumentUploadView,
    ExtractTopicsView,
    GenerateQuestionsView,
    LearningDocumentViewSet,
    RegenerateQuestionView,
)

router = DefaultRouter()
router.register("documents", LearningDocumentViewSet, basename="documents")

urlpatterns = [
    path("documents/upload/", DocumentUploadView.as_view(), name="documents-upload"),
    path("ai/extract-topics/", ExtractTopicsView.as_view(), name="ai-extract-topics"),
    path("ai/generate-questions/", GenerateQuestionsView.as_view(), name="ai-generate-questions"),
    path("ai/regenerate-question/", RegenerateQuestionView.as_view(), name="ai-regenerate-question"),
    path("", include(router.urls)),
]
