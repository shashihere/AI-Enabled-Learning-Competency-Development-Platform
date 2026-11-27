"""Official iGOT Karmayogi API sync adapter (plus structured JSON payload import)."""
from typing import Any, Dict, List, Optional

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.analytics.models import LearningActivity
from apps.learning.models import CourseEnrollment, IGOTCourse, LearningPath, LearningPathItem
from apps.notifications.models import Notification

User = get_user_model()


def get_igot_sync_status() -> Dict[str, Any]:
    base_url = getattr(settings, "IGOT_API_BASE_URL", "")
    api_key = getattr(settings, "IGOT_API_KEY", "")
    org_id = getattr(settings, "IGOT_ORG_ID", "")
    configured = bool(base_url and api_key)
    return {
        "configured": configured,
        "base_url": base_url or None,
        "org_id": org_id or None,
        "mode": "official_api" if configured else "not_configured",
        "message": (
            "Official iGOT Karmayogi API endpoint is configured."
            if configured
            else "Official iGOT Karmayogi API credentials (IGOT_API_BASE_URL / IGOT_API_KEY) are not configured. "
            "Use Certificate Upload + Admin Verification or Admin JSON Completion Import."
        ),
    }


def extract_pdf_certificate_snippet(file_path: str) -> str:
    """Extract readable text from an uploaded PDF certificate to assist Admin verification."""
    try:
        import fitz

        doc = fitz.open(file_path)
        snippets = []
        for page in doc[:2]:
            txt = (page.get_text("text") or "").strip()
            if txt:
                snippets.append(txt)
        doc.close()
        return "\n".join(snippets)[:1200]
    except Exception:
        return ""


def apply_completion_records(records: List[Dict[str, Any]], source: str = "igot_api") -> Dict[str, Any]:
    """Match external iGOT completion records against users, IGOTCourse, enrollments, and active learning path items."""
    synced_count = 0
    unmatched: List[Dict[str, Any]] = []
    now = timezone.now()

    for rec in records:
        if not isinstance(rec, dict):
            continue
        username = (rec.get("username") or "").strip()
        email = (rec.get("email") or "").strip()
        ext_course_id = (rec.get("course_id") or "").strip()
        certificate_id = (rec.get("certificate_id") or "").strip()

        user = None
        if username:
            user = User.objects.filter(username__iexact=username).first()
        if not user and email:
            user = User.objects.filter(email__iexact=email).first()

        igot_course = IGOTCourse.objects.filter(course_id__iexact=ext_course_id).first() if ext_course_id else None
        if not user or not igot_course:
            unmatched.append({"username": username, "email": email, "course_id": ext_course_id})
            continue

        # 1. Update or create CourseEnrollment
        enrollment, _ = CourseEnrollment.objects.update_or_create(
            employee=user,
            igot_course=igot_course,
            defaults={
                "status": CourseEnrollment.Status.COMPLETED,
                "progress_percent": 100.0,
                "certificate_id": certificate_id,
                "verification_status": CourseEnrollment.VerificationStatus.VERIFIED,
                "sync_source": source,
                "completed_at": now,
            },
        )

        # 2. Update matching LearningPathItem(s)
        path_items = LearningPathItem.objects.filter(
            learning_path__employee=user,
            igot_course=igot_course,
        ).select_related("learning_path")

        for item in path_items:
            item.is_completed = True
            item.completion_status = LearningPathItem.CompletionStatus.VERIFIED
            item.certificate_id = certificate_id or item.certificate_id
            item.verification_source = source
            item.verification_notes = f"Verified via {source}."
            item.verified_at = now
            item.completed_at = now
            item.save()

            lp = item.learning_path
            if not lp.items.filter(is_completed=False).exists():
                lp.status = LearningPath.Status.COMPLETED
                lp.save()

        LearningActivity.objects.create(
            employee=user,
            activity_type="course_completed",
            title=f"iGOT completion synced: {igot_course.title}",
            metadata={"enrollment_id": enrollment.id, "certificate_id": certificate_id, "source": source},
        )
        Notification.objects.create(
            user=user,
            notification_type=Notification.NotificationType.TARGET_ACHIEVED,
            title=f"iGOT Completion Synced: {igot_course.title}",
            message=f"Your completion (Certificate: {certificate_id or 'N/A'}) has been verified via {source}.",
            link="/recommendations",
        )
        synced_count += 1

    return {"synced_count": synced_count, "unmatched": unmatched}


def sync_from_official_igot_api(user: Optional[object] = None) -> Dict[str, Any]:
    """Call configured official iGOT Karmayogi API endpoint when credentials exist."""
    status_info = get_igot_sync_status()
    if not status_info["configured"]:
        return {
            "configured": False,
            "synced_count": 0,
            "unmatched": [],
            "detail": status_info["message"],
        }

    base_url = settings.IGOT_API_BASE_URL.rstrip("/")
    headers = {
        "Authorization": f"Bearer {settings.IGOT_API_KEY}",
        "Accept": "application/json",
    }
    if settings.IGOT_ORG_ID:
        headers["X-Org-Id"] = settings.IGOT_ORG_ID

    params: Dict[str, str] = {}
    if user is not None:
        params["email"] = user.email

    try:
        res = requests.get(f"{base_url}/v1/completions", headers=headers, params=params, timeout=20)
        if res.status_code != 200:
            return {
                "configured": True,
                "synced_count": 0,
                "unmatched": [],
                "detail": f"iGOT API returned HTTP {res.status_code}: {res.text[:200]}",
            }
        payload = res.json()
        records = payload if isinstance(payload, list) else payload.get("completions", [])
        result = apply_completion_records(records, source="igot_api")
        return {
            "configured": True,
            **result,
            "detail": f"Synced {result['synced_count']} completion record(s) from official iGOT API.",
        }
    except Exception as exc:
        return {
            "configured": True,
            "synced_count": 0,
            "unmatched": [],
            "detail": f"iGOT API connection error: {exc}",
        }
