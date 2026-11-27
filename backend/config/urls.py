"""Root URL configuration for /api/v1/."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpResponse, HttpResponseNotFound
from django.urls import include, path, re_path
from django.views.static import serve
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


def _get_spa_dir():
    spa_dir = getattr(settings, "SPA_DIST_DIR", settings.BASE_DIR / "spa_dist")
    if (spa_dir / "index.html").exists():
        return spa_dir
    fallback = settings.BASE_DIR.parent / "frontend" / "dist"
    return fallback


def spa_index(request):
    index_path = _get_spa_dir() / "index.html"
    if not index_path.exists():
        return HttpResponseNotFound("Frontend build not found. Run `npm run build` in frontend/.")
    return HttpResponse(index_path.read_text(encoding="utf-8"), content_type="text/html; charset=utf-8")


def spa_assets(request, path):
    return serve(request, path, document_root=str(_get_spa_dir() / "assets"))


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
else:
    urlpatterns += [
        re_path(r"^media/(?P<path>.*)$", serve, {"document_root": str(settings.MEDIA_ROOT)}),
    ]

urlpatterns += [
    re_path(r"^assets/(?P<path>.*)$", spa_assets, name="spa-assets"),
    re_path(r"^(?!api/|admin/|static/|media/|assets/).*$", spa_index, name="spa-index"),
]
