"""Deterministic competency scoring and gap analysis calculations."""
from typing import Any, Dict, List
from django.conf import settings
from django.utils import timezone

from apps.competencies.models import Competency, EmployeeCompetency, RoleCompetency


def score_to_level(score_percent: float) -> int:
    thresholds = getattr(
        settings,
        "COMPETENCY_LEVEL_THRESHOLDS",
        [(90, 5), (75, 4), (60, 3), (40, 2), (0, 1)],
    )
    for min_score, level in thresholds:
        if score_percent >= min_score:
            return level
    return 1


def get_employee_gap_report(user) -> Dict[str, Any]:
    """Compare employee's current proficiency against RoleCompetency requirements."""
    profile = getattr(user, "profile", None)
    designation = getattr(profile, "designation", None)

    if designation:
        role_reqs = list(
            RoleCompetency.objects.filter(designation=designation)
            .select_related("competency__category")
            .order_by("-importance_weight", "competency__name")
        )
    else:
        role_reqs = []

    emp_scores = {
        ec.competency_id: ec
        for ec in EmployeeCompetency.objects.filter(employee=user).select_related("competency__category")
    }

    items: List[Dict[str, Any]] = []
    if role_reqs:
        for req in role_reqs:
            ec = emp_scores.get(req.competency_id)
            current_level = ec.current_level if ec else 1
            current_score = round(ec.score, 1) if ec else 0.0
            gap = max(0, req.required_level - current_level)
            items.append(
                {
                    "competency_id": req.competency_id,
                    "competency_name": req.competency.name,
                    "competency_code": req.competency.code,
                    "category_name": req.competency.category.name,
                    "current_level": current_level,
                    "required_level": req.required_level,
                    "gap": gap,
                    "score": current_score,
                    "importance_weight": req.importance_weight,
                    "last_assessed_at": ec.last_assessed_at if ec else None,
                    "status": "On Target" if gap == 0 else "Below Target",
                }
            )
    else:
        for comp in Competency.objects.filter(is_active=True).select_related("category"):
            ec = emp_scores.get(comp.id)
            current_level = ec.current_level if ec else 1
            current_score = round(ec.score, 1) if ec else 0.0
            required_level = 3
            gap = max(0, required_level - current_level)
            items.append(
                {
                    "competency_id": comp.id,
                    "competency_name": comp.name,
                    "competency_code": comp.code,
                    "category_name": comp.category.name,
                    "current_level": current_level,
                    "required_level": required_level,
                    "gap": gap,
                    "score": current_score,
                    "importance_weight": 1.0,
                    "last_assessed_at": ec.last_assessed_at if ec else None,
                    "status": "On Target" if gap == 0 else "Below Target",
                }
            )

    overall_score = round(sum(i["score"] for i in items) / len(items), 1) if items else 0.0
    below_target_count = sum(1 for i in items if i["gap"] > 0)

    return {
        "employee_id": user.id,
        "designation": designation.title if designation else "Unassigned",
        "overall_score": overall_score,
        "skills_below_target": below_target_count,
        "total_competencies": len(items),
        "competencies": items,
    }


def upsert_employee_competency(user, competency: Competency, score_percent: float, source: str = "assessment"):
    from apps.analytics.models import CompetencyProgress
    from apps.notifications.models import Notification

    level = score_to_level(score_percent)
    obj, _ = EmployeeCompetency.objects.update_or_create(
        employee=user,
        competency=competency,
        defaults={
            "current_level": level,
            "score": round(score_percent, 2),
            "assessment_source": source,
            "last_assessed_at": timezone.now(),
        },
    )
    CompetencyProgress.objects.create(
        employee=user,
        competency=competency,
        score=round(score_percent, 2),
        level=level,
        source=source,
    )

    profile = getattr(user, "profile", None)
    designation = getattr(profile, "designation", None)
    if designation:
        req = RoleCompetency.objects.filter(designation=designation, competency=competency).first()
        if req and level >= req.required_level:
            Notification.objects.create(
                user=user,
                notification_type=Notification.NotificationType.TARGET_ACHIEVED,
                title=f"Target Achieved: {competency.name}",
                message=f"You reached Level {level} in {competency.name}, meeting your role target (Level {req.required_level}).",
                link="/competencies",
            )
    return obj
