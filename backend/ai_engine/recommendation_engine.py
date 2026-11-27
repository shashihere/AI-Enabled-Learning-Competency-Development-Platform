"""Deterministic + weighted personalized learning recommendation engine.

Implements:
    R = 0.40*G + 0.25*C + 0.15*D + 0.10*P + 0.10*H
where G, C, D, P, H are normalized to [0, 100].
"""
from typing import Any, Dict, List


DIFFICULTY_LEVEL_MAP = {
    "beginner": 1.5,
    "intermediate": 3.0,
    "advanced": 4.5,
}


def compute_recommendation_score(
    gap_levels: float,
    course_competency_weight: float,
    course_difficulty: str,
    current_level: float,
    designation_match: bool,
    already_completed: bool,
    in_progress: bool,
) -> Dict[str, float]:
    # G: competency gap relevance (0..100)
    g_score = min(100.0, max(0.0, (gap_levels / 4.0) * 100.0))
    # C: course competency match (0..100)
    c_score = min(100.0, max(0.0, course_competency_weight * 100.0))
    # D: difficulty suitability (closest to current_level + 1)
    target_diff_level = min(5.0, max(1.0, current_level + 0.75))
    course_level = DIFFICULTY_LEVEL_MAP.get((course_difficulty or "intermediate").lower(), 3.0)
    d_score = max(0.0, 100.0 - abs(target_diff_level - course_level) * 25.0)
    # P: designation relevance
    p_score = 100.0 if designation_match else 45.0
    # H: learning history relevance (penalize already completed, boost fresh or in-progress)
    if already_completed:
        h_score = 10.0
    elif in_progress:
        h_score = 70.0
    else:
        h_score = 100.0

    total = round(
        0.40 * g_score + 0.25 * c_score + 0.15 * d_score + 0.10 * p_score + 0.10 * h_score,
        2,
    )
    return {
        "total": total,
        "G": round(g_score, 1),
        "C": round(c_score, 1),
        "D": round(d_score, 1),
        "P": round(p_score, 1),
        "H": round(h_score, 1),
    }


def generate_recommendations_for_employee(user, gaps_data: List[Dict[str, Any]], limit: int = 12) -> List[Dict[str, Any]]:
    from apps.learning.models import Course, CourseEnrollment, IGOTCourse

    gap_by_comp = {g["competency_id"]: g for g in gaps_data}
    completed_course_ids = set(
        CourseEnrollment.objects.filter(employee=user, status="completed", course__isnull=False).values_list("course_id", flat=True)
    )
    in_progress_course_ids = set(
        CourseEnrollment.objects.filter(employee=user, status__in=["enrolled", "in_progress"], course__isnull=False).values_list("course_id", flat=True)
    )
    completed_igot_ids = set(
        CourseEnrollment.objects.filter(employee=user, status="completed", igot_course__isnull=False).values_list("igot_course_id", flat=True)
    )
    in_progress_igot_ids = set(
        CourseEnrollment.objects.filter(employee=user, status__in=["enrolled", "in_progress"], igot_course__isnull=False).values_list("igot_course_id", flat=True)
    )

    recommendations: List[Dict[str, Any]] = []

    # Score internal courses
    for course in Course.objects.filter(is_active=True).prefetch_related("course_competencies__competency"):
        best_score = None
        best_comp = None
        for mapping in course.course_competencies.all():
            gap_info = gap_by_comp.get(mapping.competency_id)
            gap_val = gap_info["gap"] if gap_info else 0.5
            curr_lvl = gap_info["current_level"] if gap_info else 2.0
            designation_match = gap_info is not None
            breakdown = compute_recommendation_score(
                gap_levels=gap_val,
                course_competency_weight=mapping.relevance_weight,
                course_difficulty=course.difficulty,
                current_level=curr_lvl,
                designation_match=designation_match,
                already_completed=course.id in completed_course_ids,
                in_progress=course.id in in_progress_course_ids,
            )
            if best_score is None or breakdown["total"] > best_score["total"]:
                best_score = breakdown
                best_comp = mapping.competency
        if best_score:
            recommendations.append(
                {
                    "source_type": "internal",
                    "course_id": course.id,
                    "igot_course_id": None,
                    "title": course.title,
                    "description": course.description,
                    "provider": course.provider,
                    "course_url": course.course_url,
                    "duration_hours": course.duration_hours,
                    "difficulty": course.difficulty,
                    "language": course.language,
                    "competency_id": best_comp.id if best_comp else None,
                    "competency_name": best_comp.name if best_comp else "",
                    "recommendation_score": best_score["total"],
                    "score_breakdown": best_score,
                    "already_completed": course.id in completed_course_ids,
                    "is_enrolled": course.id in in_progress_course_ids or course.id in completed_course_ids,
                }
            )

    # Score iGOT catalog courses
    for igot in IGOTCourse.objects.all().prefetch_related("competencies"):
        best_score = None
        best_comp = None
        for comp in igot.competencies.all():
            gap_info = gap_by_comp.get(comp.id)
            gap_val = gap_info["gap"] if gap_info else 0.5
            curr_lvl = gap_info["current_level"] if gap_info else 2.0
            breakdown = compute_recommendation_score(
                gap_levels=gap_val,
                course_competency_weight=0.95,
                course_difficulty=igot.difficulty,
                current_level=curr_lvl,
                designation_match=gap_info is not None,
                already_completed=igot.id in completed_igot_ids,
                in_progress=igot.id in in_progress_igot_ids,
            )
            if best_score is None or breakdown["total"] > best_score["total"]:
                best_score = breakdown
                best_comp = comp
        if best_score:
            recommendations.append(
                {
                    "source_type": "igot",
                    "course_id": None,
                    "igot_course_id": igot.id,
                    "external_id": igot.course_id,
                    "title": igot.title,
                    "description": igot.description,
                    "provider": igot.provider,
                    "course_url": igot.course_url,
                    "duration_hours": igot.duration_hours,
                    "difficulty": igot.difficulty,
                    "language": igot.language,
                    "competency_id": best_comp.id if best_comp else None,
                    "competency_name": best_comp.name if best_comp else "",
                    "recommendation_score": best_score["total"],
                    "score_breakdown": best_score,
                    "already_completed": igot.id in completed_igot_ids,
                    "is_enrolled": igot.id in in_progress_igot_ids or igot.id in completed_igot_ids,
                }
            )

    recommendations.sort(key=lambda r: (not r["already_completed"], r["recommendation_score"]), reverse=True)
    return recommendations[:limit]
