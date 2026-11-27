import csv
import random

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import IsAdmin
from apps.analytics.models import LearningActivity
from apps.assessments.models import (
    Assessment,
    AssessmentAttempt,
    AssessmentQuestion,
    AttemptAnswer,
    Question,
    QuestionBank,
)
from apps.assessments.serializers import (
    AssessmentAttemptSerializer,
    AssessmentSerializer,
    QuestionBankSerializer,
    QuestionSerializer,
    QuestionStudentSerializer,
)
from apps.competencies.models import Competency
from apps.competencies.services import score_to_level, upsert_employee_competency
from apps.notifications.models import Notification

User = get_user_model()


class QuestionBankViewSet(viewsets.ModelViewSet):
    queryset = QuestionBank.objects.select_related("competency", "department").all()
    serializer_class = QuestionBankSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdmin()]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class QuestionViewSet(viewsets.ModelViewSet):
    queryset = Question.objects.select_related("competency", "document", "question_bank").prefetch_related("options").all()
    serializer_class = QuestionSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        qs = super().get_queryset()
        bank_id = self.request.query_params.get("question_bank")
        approval = self.request.query_params.get("approval_status")
        competency_id = self.request.query_params.get("competency")
        if bank_id:
            qs = qs.filter(question_bank_id=bank_id)
        if approval:
            qs = qs.filter(approval_status=approval)
        if competency_id:
            qs = qs.filter(competency_id=competency_id)
        return qs

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, approval_status=Question.ApprovalStatus.APPROVED)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        question = self.get_object()
        question.approval_status = Question.ApprovalStatus.APPROVED
        question.reviewed_by = request.user
        question.save()
        return Response(QuestionSerializer(question).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        question = self.get_object()
        question.approval_status = Question.ApprovalStatus.REJECTED
        question.reviewed_by = request.user
        question.save()
        return Response(QuestionSerializer(question).data)

    @action(detail=False, methods=["post"])
    def bulk_approve(self, request):
        ids = request.data.get("question_ids", [])
        updated = Question.objects.filter(id__in=ids).update(
            approval_status=Question.ApprovalStatus.APPROVED, reviewed_by=request.user
        )
        return Response({"approved": updated})

    @action(detail=False, methods=["get"])
    def export_csv(self, request):
        qs = self.get_queryset()
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="question_bank.csv"'
        writer = csv.writer(response)
        writer.writerow(["ID", "Type", "Difficulty", "Competency", "Status", "Question", "Correct Answer", "Explanation", "Source Page"])
        for q in qs:
            writer.writerow([
                q.id,
                q.question_type,
                q.difficulty,
                q.competency.name if q.competency else "",
                q.approval_status,
                q.question_text,
                q.correct_answer,
                q.explanation,
                q.source_page or "",
            ])
        return response


class AssessmentViewSet(viewsets.ModelViewSet):
    queryset = Assessment.objects.select_related("designation", "department").prefetch_related("assessment_questions").all()
    serializer_class = AssessmentSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve", "start", "submit", "results", "my_attempts"):
            return [IsAuthenticated()]
        return [IsAdmin()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == "employee":
            profile = getattr(user, "profile", None)
            dept = getattr(profile, "department", None)
            desig = getattr(profile, "designation", None)
            qs = qs.filter(is_published=True).filter(
                Q(assigned_to=user)
                | (Q(department__isnull=True) & Q(designation__isnull=True) & Q(assigned_to__isnull=True))
                | (Q(department=dept) if dept else Q(pk__in=[]))
                | (Q(designation=desig) if desig else Q(pk__in=[]))
            ).distinct()
        return qs

    def perform_create(self, serializer):
        assessment = serializer.save(created_by=self.request.user)
        self._notify_assigned_users(assessment)

    def _notify_assigned_users(self, assessment: Assessment):
        recipients = set(assessment.assigned_to.all())
        if assessment.department:
            recipients.update(User.objects.filter(profile__department=assessment.department, is_active=True))
        if assessment.designation:
            recipients.update(User.objects.filter(profile__designation=assessment.designation, is_active=True))
        for recipient in recipients:
            Notification.objects.create(
                user=recipient,
                notification_type=Notification.NotificationType.ASSESSMENT_ASSIGNED,
                title=f"Assessment Assigned: {assessment.title}",
                message=f"You have a {assessment.time_limit_minutes}-minute {assessment.get_assessment_type_display()}.",
                link=f"/assessments/{assessment.id}/take",
            )

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        assessment = self.get_object()
        aq_items = list(
            assessment.assessment_questions.select_related("question__competency").prefetch_related("question__options")
        )
        if not aq_items:
            return Response({"detail": "This assessment has no questions yet."}, status=status.HTTP_400_BAD_REQUEST)

        if assessment.shuffle_questions:
            random.shuffle(aq_items)

        total_marks = sum(item.marks for item in aq_items)
        attempt = AssessmentAttempt.objects.create(
            assessment=assessment,
            employee=request.user,
            status=AssessmentAttempt.Status.IN_PROGRESS,
            total_marks=total_marks,
        )

        questions_payload = []
        for item in aq_items:
            q_data = QuestionStudentSerializer(item.question).data
            q_data["marks"] = item.marks
            questions_payload.append(q_data)

        return Response(
            {
                "attempt_id": attempt.id,
                "assessment": {
                    "id": assessment.id,
                    "title": assessment.title,
                    "assessment_type": assessment.assessment_type,
                    "time_limit_minutes": assessment.time_limit_minutes,
                    "negative_marking": assessment.negative_marking,
                },
                "questions": questions_payload,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        assessment = self.get_object()
        attempt_id = request.data.get("attempt_id")
        answers_map = request.data.get("answers", {})
        timed_out = bool(request.data.get("timed_out", False))

        attempt = AssessmentAttempt.objects.filter(
            id=attempt_id, assessment=assessment, employee=request.user
        ).first()
        if not attempt:
            return Response({"detail": "Assessment attempt not found."}, status=status.HTTP_404_NOT_FOUND)
        if attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
            return Response(AssessmentAttemptSerializer(attempt).data)

        aq_items = list(assessment.assessment_questions.select_related("question__competency"))
        marks_obtained = 0.0
        total_marks = 0.0
        comp_stats = {}

        for item in aq_items:
            q = item.question
            total_marks += item.marks
            selected = str(answers_map.get(str(q.id), answers_map.get(q.id, "")) or "").strip()

            if q.question_type == Question.QuestionType.FILL_BLANK:
                is_correct = selected.lower() == q.correct_answer.strip().lower()
            else:
                is_correct = selected.upper() == q.correct_answer.strip().upper()

            if is_correct:
                awarded = item.marks
            elif selected and assessment.negative_marking > 0:
                awarded = -assessment.negative_marking
            else:
                awarded = 0.0

            marks_obtained += awarded
            AttemptAnswer.objects.update_or_create(
                attempt=attempt,
                question=q,
                defaults={
                    "selected_answer": selected,
                    "is_correct": is_correct,
                    "marks_awarded": awarded,
                },
            )

            if q.competency:
                cid = q.competency.id
                if cid not in comp_stats:
                    comp_stats[cid] = {
                        "competency": q.competency,
                        "name": q.competency.name,
                        "correct": 0,
                        "total": 0,
                    }
                comp_stats[cid]["total"] += 1
                if is_correct:
                    comp_stats[cid]["correct"] += 1

        marks_obtained = max(0.0, marks_obtained)
        percentage = round((marks_obtained / total_marks) * 100.0, 2) if total_marks > 0 else 0.0

        breakdown = {}
        for cid, st in comp_stats.items():
            pct = round((st["correct"] / st["total"]) * 100.0, 2) if st["total"] else 0.0
            lvl = score_to_level(pct)
            breakdown[str(cid)] = {
                "competency_id": cid,
                "competency_name": st["name"],
                "correct": st["correct"],
                "total": st["total"],
                "score": pct,
                "level": lvl,
            }
            # Only update permanent competency profile if assessment qualifies (not small practice quiz)
            if assessment.updates_competency and assessment.assessment_type != Assessment.AssessmentType.PRACTICE:
                upsert_employee_competency(
                    request.user,
                    st["competency"],
                    pct,
                    source=assessment.assessment_type,
                )

        attempt.status = AssessmentAttempt.Status.TIMED_OUT if timed_out else AssessmentAttempt.Status.SUBMITTED
        attempt.submitted_at = timezone.now()
        attempt.total_marks = total_marks
        attempt.marks_obtained = round(marks_obtained, 2)
        attempt.percentage = percentage
        attempt.competency_breakdown = breakdown
        attempt.save()

        LearningActivity.objects.create(
            employee=request.user,
            activity_type="baseline_completed" if assessment.assessment_type == "baseline" else "assessment_completed",
            title=f"Completed {assessment.title} ({percentage:.1f}%)",
            metadata={"assessment_id": assessment.id, "attempt_id": attempt.id, "percentage": percentage},
        )
        Notification.objects.create(
            user=request.user,
            notification_type=Notification.NotificationType.RESULT_PUBLISHED,
            title=f"Result Published: {assessment.title}",
            message=f"You scored {percentage:.1f}% ({marks_obtained:.1f}/{total_marks:.1f}).",
            link=f"/assessments/{assessment.id}/results",
        )

        return Response(AssessmentAttemptSerializer(attempt).data)

    @action(detail=True, methods=["get"])
    def results(self, request, pk=None):
        assessment = self.get_object()
        attempts = AssessmentAttempt.objects.filter(
            assessment=assessment, employee=request.user
        ).prefetch_related("answers__question__options", "answers__question__competency")
        return Response(AssessmentAttemptSerializer(attempts, many=True).data)

    @action(detail=False, methods=["get"])
    def my_attempts(self, request):
        attempts = AssessmentAttempt.objects.filter(employee=request.user).select_related("assessment")[:25]
        return Response(AssessmentAttemptSerializer(attempts, many=True).data)
