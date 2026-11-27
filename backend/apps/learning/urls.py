from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.learning.views import (
    CourseViewSet,
    EnrollCourseView,
    IGOTCourseViewSet,
    IGOTSyncView,
    LearningPathViewSet,
    LearningVerificationViewSet,
    PersonalizedRecommendationsView,
)

router = DefaultRouter()
router.register("courses", CourseViewSet, basename="courses")
router.register("igot", IGOTCourseViewSet, basename="igot-courses")
router.register("paths", LearningPathViewSet, basename="learning-paths")
router.register("verifications", LearningVerificationViewSet, basename="learning-verifications")

urlpatterns = [
    path("recommendations/", PersonalizedRecommendationsView.as_view(), name="learning-recommendations"),
    path("enroll/", EnrollCourseView.as_view(), name="learning-enroll"),
    path("igot/sync/", IGOTSyncView.as_view(), name="igot-sync"),
    path("", include(router.urls)),
]
