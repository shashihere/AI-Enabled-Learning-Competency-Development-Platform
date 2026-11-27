"""Root URL configuration for /api/v1/."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    return Response(
        {
            "status": "ok",
            "service": "AI-Enabled Learning & Competency Development Platform",
            "ai_provider": settings.AI_PROVIDER,
            "hf_model": settings.HF_MODEL,
            "hf_token_configured": bool(settings.HF_TOKEN),
        }
    )


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", health_check, name="health-check"),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/organization/", include("apps.organization.urls")),
    path("api/v1/competencies/", include("apps.competencies.urls")),
    path("api/v1/learning/", include("apps.learning.urls")),
    path("api/v1/", include("apps.documents.urls")),
    path("api/v1/", include("apps.assessments.urls")),
    path("api/v1/analytics/", include("apps.analytics.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
