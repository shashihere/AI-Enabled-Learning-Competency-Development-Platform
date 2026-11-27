from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.analytics.models import CompetencyProgress
from apps.assessments.models import Assessment, AssessmentQuestion, Question
from apps.competencies.models import (
    Competency,
    CompetencyCategory,
    EmployeeCompetency,
    RoleCompetency,
)
from apps.competencies.serializers import (
    CompetencyCategorySerializer,
    CompetencySerializer,
    EmployeeCompetencySerializer,
    RoleCompetencySerializer,
)
from apps.competencies.services import get_employee_gap_report


class CompetencyCategoryViewSet(viewsets.ModelViewSet):
    queryset = CompetencyCategory.objects.all()
    serializer_class = CompetencyCategorySerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdmin()]


class CompetencyViewSet(viewsets.ModelViewSet):
    queryset = Competency.objects.select_related("category").all()
    serializer_class = CompetencySerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdmin()]


class RoleCompetencyViewSet(viewsets.ModelViewSet):
    queryset = RoleCompetency.objects.select_related("designation", "competency").all()
    serializer_class = RoleCompetencySerializer

    def get_queryset(self):
        qs = super().get_queryset()
        designation_id = self.request.query_params.get("designation")
        if designation_id:
            qs = qs.filter(designation_id=designation_id)
        return qs

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdmin()]


class MyCompetencyProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        scores = EmployeeCompetency.objects.filter(employee=request.user).select_related("competency__category")
        gap_report = get_employee_gap_report(request.user)
        return Response(
            {
                "profile": EmployeeCompetencySerializer(scores, many=True).data,
                "gap_summary": gap_report,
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
        data = [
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
        return Response(data)


class StartBaselineAssessmentView(APIView):
    """Finds or builds a role-aligned baseline assessment for the employee."""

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
            comp_ids = list(
                RoleCompetency.objects.filter(designation=designation).values_list("competency_id", flat=True)
            )
            questions = list(
                Question.objects.filter(
                    approval_status=Question.ApprovalStatus.APPROVED,
                    competency_id__in=comp_ids,
                )[:15]
            )
            if not questions:
                questions = list(Question.objects.filter(approval_status=Question.ApprovalStatus.APPROVED)[:15])
            if not questions:
                return Response(
                    {"detail": "No approved questions available yet for baseline assessment."},
                    status=status.HTTP_404_NOT_FOUND,
                )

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
