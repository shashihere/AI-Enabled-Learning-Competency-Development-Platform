import csv
from collections import Counter

from django.contrib.auth import get_user_model
from django.db.models import Avg
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_engine.recommendation_engine import generate_recommendations_for_employee
from apps.accounts.models import Department
from apps.accounts.permissions import IsAdmin
from apps.assessments.models import Assessment, AssessmentAttempt, AssessmentQuestion, LearningDocument, Question
from apps.competencies.models import (
    Competency,
    CompetencyCategory,
    CompetencyProgress,
    EmployeeCompetency,
    LearningActivity,
    RoleCompetency,
)
from apps.competencies.serializers import (
    CompetencyCategorySerializer,
    CompetencySerializer,
    EmployeeCompetencySerializer,
    RoleCompetencySerializer,
)
from apps.competencies.services import get_employee_gap_report
from apps.learning.models import Course, CourseEnrollment, IGOTCourse, LearningPath

User = get_user_model()


class CompetencyCategoryViewSet(viewsets.ModelViewSet):
    queryset = CompetencyCategory.objects.all()
    serializer_class = CompetencyCategorySerializer

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsAdmin()]


class CompetencyViewSet(viewsets.ModelViewSet):
    queryset = Competency.objects.select_related("category").all()
    serializer_class = CompetencySerializer

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsAdmin()]


class RoleCompetencyViewSet(viewsets.ModelViewSet):
    queryset = RoleCompetency.objects.select_related("designation", "competency").all()
    serializer_class = RoleCompetencySerializer

    def get_queryset(self):
        qs = super().get_queryset()
        designation_id = self.request.query_params.get("designation")
        return qs.filter(designation_id=designation_id) if designation_id else qs

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsAdmin()]


class MyCompetencyProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        scores = EmployeeCompetency.objects.filter(employee=request.user).select_related("competency__category")
        return Response(
            {
                "profile": EmployeeCompetencySerializer(scores, many=True).data,
                "gap_summary": get_employee_gap_report(request.user),
            }
        )


class CompetencyGapsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(get_employee_gap_report(request.user))


class CompetencyProgressView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        history = CompetencyProgress.objects.filter(employee=request.user).select_related("competency")[:50]
        return Response(
            [
                {
                    "id": item.id,
                    "competency_id": item.competency_id,
                    "competency_name": item.competency.name,
                    "score": item.score,
                    "level": item.level,
                    "source": item.source,
                    "recorded_at": item.recorded_at,
                }
                for item in history
            ]
        )


class StartBaselineAssessmentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        profile = getattr(request.user, "profile", None)
        designation = getattr(profile, "designation", None)
        if not designation:
            return Response(
                {"detail": "Please assign your job designation in My Profile before starting a baseline assessment."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        assessment = Assessment.objects.filter(
            assessment_type=Assessment.AssessmentType.BASELINE,
            designation=designation,
            is_published=True,
        ).first()

        if not assessment:
            comp_ids = list(RoleCompetency.objects.filter(designation=designation).values_list("competency_id", flat=True))
            questions = list(Question.objects.filter(approval_status=Question.ApprovalStatus.APPROVED, competency_id__in=comp_ids)[:15])
            if not questions:
                questions = list(Question.objects.filter(approval_status=Question.ApprovalStatus.APPROVED)[:15])
            if not questions:
                return Response({"detail": "No approved questions available yet."}, status=status.HTTP_404_NOT_FOUND)

            assessment = Assessment.objects.create(
                title=f"Baseline Competency Assessment — {designation.title}",
                description=f"Role-based baseline assessment evaluating competencies for {designation.title}.",
                assessment_type=Assessment.AssessmentType.BASELINE,
                designation=designation,
                time_limit_minutes=25,
                updates_competency=True,
                is_published=True,
                created_by=request.user,
            )
            for idx, q in enumerate(questions, start=1):
                AssessmentQuestion.objects.create(assessment=assessment, question=q, order=idx, marks=1.0)

        return Response(
            {
                "assessment_id": assessment.id,
                "title": assessment.title,
                "designation": designation.title,
                "question_count": assessment.assessment_questions.count(),
                "time_limit_minutes": assessment.time_limit_minutes,
            }
        )


class DashboardAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        gap_report = get_employee_gap_report(user)
        enrollments = CourseEnrollment.objects.filter(employee=user)
        attempts = AssessmentAttempt.objects.filter(employee=user, status__in=["submitted", "timed_out"])

        employee_payload = {
            "overall_competency_score": gap_report["overall_score"],
            "skills_below_target": gap_report["skills_below_target"],
            "total_competencies": gap_report["total_competencies"],
            "courses_completed": enrollments.filter(status="completed").count(),
            "courses_active": enrollments.filter(status__in=["enrolled", "in_progress"]).count(),
            "assessments_taken": attempts.count(),
            "average_assessment_score": round(attempts.aggregate(avg=Avg("percentage"))["avg"] or 0.0, 1),
            "competency_gaps": gap_report["competencies"],
            "recommended_courses": generate_recommendations_for_employee(user, gap_report["competencies"], limit=5),
            "active_learning_paths": LearningPath.objects.filter(employee=user, status="active").count(),
            "pending_assessments_count": Assessment.objects.filter(is_published=True).count(),
            "recent_activities": list(
                LearningActivity.objects.filter(employee=user).values("id", "activity_type", "title", "created_at")[:8]
            ),
        }

        if user.role == "admin" or user.is_superuser:
            employees_qs = User.objects.filter(role="employee")
            all_attempts = AssessmentAttempt.objects.filter(status__in=["submitted", "timed_out"])
            total_enr = CourseEnrollment.objects.count()
            done_enr = CourseEnrollment.objects.filter(status="completed").count()

            shortage_counter = Counter()
            gap_distribution = {"On Target": 0, "Gap 1 Level": 0, "Gap 2+ Levels": 0}
            for emp in employees_qs.select_related("profile__designation"):
                for item in get_employee_gap_report(emp)["competencies"]:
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
                "average_assessment_score": round(all_attempts.aggregate(avg=Avg("percentage"))["avg"] or 0.0, 1),
                "training_completion_rate": round((done_enr / total_enr) * 100.0, 1) if total_enr else 0.0,
                "gap_distribution": [{"name": k, "value": v} for k, v in gap_distribution.items()],
                "top_skill_shortages": [
                    {"competency": name, "employees_below_target": cnt} for name, cnt in shortage_counter.most_common(6)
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
        rows = []
        for dept in Department.objects.all():
            emp_ids = list(User.objects.filter(profile__department=dept, role="employee").values_list("id", flat=True))
            rows.append(
                {
                    "id": dept.id,
                    "department": dept.name,
                    "code": dept.code,
                    "employee_count": len(emp_ids),
                    "avg_competency_score": round(
                        EmployeeCompetency.objects.filter(employee_id__in=emp_ids).aggregate(avg=Avg("score"))["avg"] or 0.0,
                        1,
                    ),
                    "avg_assessment_score": round(
                        AssessmentAttempt.objects.filter(
                            employee_id__in=emp_ids, status__in=["submitted", "timed_out"]
                        ).aggregate(avg=Avg("percentage"))["avg"]
                        or 0.0,
                        1,
                    ),
                    "courses_completed": CourseEnrollment.objects.filter(employee_id__in=emp_ids, status="completed").count(),
                    "courses_enrolled": CourseEnrollment.objects.filter(employee_id__in=emp_ids).count(),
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
