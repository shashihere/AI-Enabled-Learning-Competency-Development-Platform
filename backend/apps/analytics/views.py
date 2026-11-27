import csv
from collections import Counter

from django.contrib.auth import get_user_model
from django.db.models import Avg, Count
from django.http import HttpResponse
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_engine.recommendation_engine import generate_recommendations_for_employee
from apps.accounts.permissions import IsAdmin
from apps.analytics.models import CompetencyProgress, LearningActivity
from apps.assessments.models import Assessment, AssessmentAttempt, Question
from apps.competencies.models import Competency, EmployeeCompetency
from apps.competencies.services import get_employee_gap_report
from apps.documents.models import LearningDocument
from apps.learning.models import Course, CourseEnrollment, IGOTCourse, LearningPath
from apps.organization.models import Department

User = get_user_model()


class DashboardAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        gap_report = get_employee_gap_report(user)
        enrollments = CourseEnrollment.objects.filter(employee=user)
        completed_courses = enrollments.filter(status="completed").count()
        active_courses = enrollments.filter(status__in=["enrolled", "in_progress"]).count()
        attempts = AssessmentAttempt.objects.filter(employee=user, status__in=["submitted", "timed_out"])
        avg_score = round(attempts.aggregate(avg=Avg("percentage"))["avg"] or 0.0, 1)
        recs = generate_recommendations_for_employee(user, gap_report["competencies"], limit=5)

        progress_series = list(
            CompetencyProgress.objects.filter(employee=user)
            .select_related("competency")
            .order_by("recorded_at")
            .values("competency__name", "score", "level", "recorded_at")[:30]
        )

        employee_payload = {
            "overall_competency_score": gap_report["overall_score"],
            "skills_below_target": gap_report["skills_below_target"],
            "total_competencies": gap_report["total_competencies"],
            "courses_completed": completed_courses,
            "courses_active": active_courses,
            "assessments_taken": attempts.count(),
            "average_assessment_score": avg_score,
            "competency_gaps": gap_report["competencies"],
            "recommended_courses": recs,
            "active_learning_paths": LearningPath.objects.filter(employee=user, status="active").count(),
            "pending_assessments_count": Assessment.objects.filter(is_published=True).count(),
            "recent_activities": list(
                LearningActivity.objects.filter(employee=user).values("id", "activity_type", "title", "created_at")[:8]
            ),
            "progress_over_time": progress_series,
        }

        if user.role == "admin" or user.is_superuser:
            employees_qs = User.objects.filter(role="employee")

            all_attempts = AssessmentAttempt.objects.filter(status__in=["submitted", "timed_out"])
            avg_platform_score = round(all_attempts.aggregate(avg=Avg("percentage"))["avg"] or 0.0, 1)
            total_enrollments = CourseEnrollment.objects.count()
            completed_enrollments = CourseEnrollment.objects.filter(status="completed").count()
            completion_rate = round((completed_enrollments / total_enrollments) * 100.0, 1) if total_enrollments else 0.0

            # Gap distribution across employees
            shortage_counter = Counter()
            gap_distribution = {"On Target": 0, "Gap 1 Level": 0, "Gap 2+ Levels": 0}
            for emp in employees_qs.select_related("profile__designation"):
                rep = get_employee_gap_report(emp)
                for item in rep["competencies"]:
                    if item["gap"] == 0:
                        gap_distribution["On Target"] += 1
                    elif item["gap"] == 1:
                        gap_distribution["Gap 1 Level"] += 1
                        shortage_counter[item["competency_name"]] += 1
                    else:
                        gap_distribution["Gap 2+ Levels"] += 1
                        shortage_counter[item["competency_name"]] += 1

            admin_payload = {
                "total_employees": employees_qs.count(),
                "total_departments": Department.objects.count(),
                "total_courses": Course.objects.count() + IGOTCourse.objects.count(),
                "total_documents": LearningDocument.objects.count(),
                "ai_questions_total": Question.objects.filter(created_by_ai=True).count(),
                "ai_questions_approved": Question.objects.filter(created_by_ai=True, approval_status="approved").count(),
                "pending_review_questions": Question.objects.filter(approval_status="pending").count(),
                "average_assessment_score": avg_platform_score,
                "training_completion_rate": completion_rate,
                "gap_distribution": [{"name": k, "value": v} for k, v in gap_distribution.items()],
                "top_skill_shortages": [
                    {"competency": name, "employees_below_target": cnt}
                    for name, cnt in shortage_counter.most_common(6)
                ],
                "recent_activities": list(
                    LearningActivity.objects.select_related("employee")
                    .values("id", "employee__username", "activity_type", "title", "created_at")[:10]
                ),
            }
            return Response({"role": user.role, "employee": employee_payload, "admin": admin_payload})

        return Response({"role": user.role, "employee": employee_payload})


class DepartmentAnalyticsView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        departments = Department.objects.all()
        rows = []
        for dept in departments:
            emp_ids = list(User.objects.filter(profile__department=dept, role="employee").values_list("id", flat=True))
            avg_comp = round(
                EmployeeCompetency.objects.filter(employee_id__in=emp_ids).aggregate(avg=Avg("score"))["avg"] or 0.0,
                1,
            )
            avg_assess = round(
                AssessmentAttempt.objects.filter(
                    employee_id__in=emp_ids, status__in=["submitted", "timed_out"]
                ).aggregate(avg=Avg("percentage"))["avg"]
                or 0.0,
                1,
            )
            enrollments_total = CourseEnrollment.objects.filter(employee_id__in=emp_ids).count()
            enrollments_done = CourseEnrollment.objects.filter(employee_id__in=emp_ids, status="completed").count()
            rows.append(
                {
                    "id": dept.id,
                    "department": dept.name,
                    "code": dept.code,
                    "employee_count": len(emp_ids),
                    "avg_competency_score": avg_comp,
                    "avg_assessment_score": avg_assess,
                    "courses_completed": enrollments_done,
                    "courses_enrolled": enrollments_total,
                }
            )
        return Response(rows)


class ReportsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        report_type = request.query_params.get("type", "employee")
        export_format = request.query_params.get("export", "json")

        if report_type == "department" and (request.user.role == "admin" or request.user.is_superuser):
            data = DepartmentAnalyticsView().get(request).data
            if export_format == "csv":
                resp = HttpResponse(content_type="text/csv")
                resp["Content-Disposition"] = 'attachment; filename="department_competency_report.csv"'
                writer = csv.writer(resp)
                writer.writerow(["Department", "Code", "Employees", "Avg Competency %", "Avg Assessment %", "Courses Completed"])
                for r in data:
                    writer.writerow([r["department"], r["code"], r["employee_count"], r["avg_competency_score"], r["avg_assessment_score"], r["courses_completed"]])
                return resp
            return Response({"report_type": "department", "rows": data})

        gap_report = get_employee_gap_report(request.user)
        if export_format == "csv":
            resp = HttpResponse(content_type="text/csv")
            resp["Content-Disposition"] = f'attachment; filename="competency_report_{request.user.username}.csv"'
            writer = csv.writer(resp)
            writer.writerow(["Competency", "Category", "Current Level", "Required Level", "Gap", "Score %", "Status"])
            for c in gap_report["competencies"]:
                writer.writerow([c["competency_name"], c["category_name"], c["current_level"], c["required_level"], c["gap"], c["score"], c["status"]])
            return resp

        return Response({"report_type": "employee", "report": gap_report})
