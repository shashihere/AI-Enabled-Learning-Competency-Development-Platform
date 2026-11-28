import csv
import random
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_engine.document_rag import (
    chunk_pages,
    extract_pages_from_file,
    extract_topics_from_text,
    match_competency_for_text,
)
from ai_engine.quiz_generator import generate_questions_from_document
from apps.accounts.models import Notification
from apps.accounts.permissions import IsAdmin
from apps.assessments.models import (
    Assessment,
    AssessmentAttempt,
    AttemptAnswer,
    DocumentChunk,
    DocumentTopic,
    LearningDocument,
    Question,
    QuestionBank,
    QuestionOption,
)
from apps.assessments.serializers import (
    AssessmentAttemptSerializer,
    AssessmentSerializer,
    LearningDocumentSerializer,
    QuestionBankSerializer,
    QuestionSerializer,
    QuestionStudentSerializer,
)
from apps.competencies.models import Competency, LearningActivity
from apps.competencies.services import score_to_level, upsert_employee_competency

User = get_user_model()


def process_learning_document(doc: LearningDocument) -> None:
    doc.processing_status = LearningDocument.ProcessingStatus.PROCESSING
    doc.save(update_fields=["processing_status"])
    try:
        pages, full_text = extract_pages_from_file(doc.file.path, doc.file_type)
        doc.extracted_text = full_text
        doc.page_count = len(pages)
        chunks = chunk_pages(pages)

        doc.chunks.all().delete()
        DocumentChunk.objects.bulk_create(
            [
                DocumentChunk(
                    document=doc,
                    chunk_index=c["chunk_index"],
                    page_number=c["page_number"],
                    content=c["content"],
                    token_count=c["token_count"],
                )
                for c in chunks
            ]
        )
        doc.processing_status = LearningDocument.ProcessingStatus.COMPLETED
        doc.processing_message = f"Extracted {len(pages)} pages and {len(chunks)} chunks."
        doc.save()
    except Exception as exc:
        doc.processing_status = LearningDocument.ProcessingStatus.FAILED
        doc.processing_message = str(exc)
        doc.save()


class LearningDocumentViewSet(viewsets.ModelViewSet):
    queryset = LearningDocument.objects.select_related("uploaded_by", "department").prefetch_related("topics").all()
    serializer_class = LearningDocumentSerializer

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve", "status") else [IsAdmin()]

    @action(detail=True, methods=["get"])
    def status(self, request, pk=None):
        doc = self.get_object()
        return Response(
            {
                "id": doc.id,
                "title": doc.title,
                "processing_status": doc.processing_status,
                "processing_message": doc.processing_message,
                "page_count": doc.page_count,
                "chunk_count": doc.chunks.count(),
            }
        )


class DocumentUploadView(APIView):
    permission_classes = [IsAdmin]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response({"detail": "Please attach a PDF, DOCX, or TXT file."}, status=status.HTTP_400_BAD_REQUEST)

        ext = Path(file_obj.name).suffix.lower()
        allowed = getattr(settings, "ALLOWED_DOCUMENT_EXTENSIONS", {".pdf", ".docx", ".txt"})
        if ext not in allowed:
            return Response(
                {"detail": f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(allowed))}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if file_obj.size > getattr(settings, "MAX_UPLOAD_SIZE_MB", 20) * 1024 * 1024:
            return Response({"detail": "File exceeds maximum allowed size (20 MB)."}, status=status.HTTP_400_BAD_REQUEST)

        doc = LearningDocument.objects.create(
            title=(request.data.get("title") or Path(file_obj.name).stem).strip(),
            description=request.data.get("description", ""),
            uploaded_by=request.user,
            department_id=request.data.get("department") or None,
            file=file_obj,
            file_type=ext.lstrip("."),
            file_size=file_obj.size,
        )
        process_learning_document(doc)
        LearningActivity.objects.create(
            employee=request.user,
            activity_type="document_uploaded",
            title=f"Uploaded training material: {doc.title}",
            metadata={"document_id": doc.id, "file_type": doc.file_type},
        )
        return Response(LearningDocumentSerializer(doc).data, status=status.HTTP_201_CREATED)


class ExtractTopicsView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request):
        doc = LearningDocument.objects.filter(id=request.data.get("document_id")).first()
        if not doc:
            return Response({"detail": "Document not found."}, status=status.HTTP_404_NOT_FOUND)
        if not doc.extracted_text:
            process_learning_document(doc)

        result = extract_topics_from_text(doc.extracted_text, doc.title)
        competencies = Competency.objects.select_related("category").filter(is_active=True)
        doc.topics.all().delete()
        created_topics = []
        for t in result["topics"]:
            matched_comp = match_competency_for_text(f"{t.get('title', '')} {t.get('summary', '')}", competencies)
            topic_obj = DocumentTopic.objects.create(
                document=doc,
                title=str(t.get("title", "Topic"))[:250],
                summary=str(t.get("summary", "")),
                keywords=t.get("keywords", []) if isinstance(t.get("keywords"), list) else [],
                suggested_competency=matched_comp,
                page_range=str(t.get("page_range", "1"))[:45],
            )
            created_topics.append(
                {
                    "id": topic_obj.id,
                    "title": topic_obj.title,
                    "summary": topic_obj.summary,
                    "keywords": topic_obj.keywords,
                    "suggested_competency": matched_comp.id if matched_comp else None,
                    "suggested_competency_name": matched_comp.name if matched_comp else None,
                    "page_range": topic_obj.page_range,
                }
            )
        return Response(
            {
                "document_id": doc.id,
                "topics": created_topics,
                "provider": result["provider"],
                "model": result["model"],
                "used_fallback": result["used_fallback"],
                "note": result["note"],
            }
        )


class GenerateQuestionsView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request):
        doc_id = request.data.get("document_id")
        question_bank_id = request.data.get("question_bank_id")
        competency_id = request.data.get("competency_id")
        num_questions = max(1, min(50, int(request.data.get("num_questions", 5))))
        difficulty = (request.data.get("difficulty") or "medium").lower()
        question_type = (request.data.get("question_type") or "mcq").lower()
        topic = (request.data.get("topic") or "").strip()

        doc = LearningDocument.objects.filter(id=doc_id).first()
        if not doc:
            return Response({"detail": "Document not found."}, status=status.HTTP_404_NOT_FOUND)
        if doc.processing_status != LearningDocument.ProcessingStatus.COMPLETED:
            process_learning_document(doc)

        if question_bank_id:
            bank = QuestionBank.objects.filter(id=question_bank_id).first()
            if not bank:
                return Response({"detail": "Question bank not found."}, status=status.HTTP_404_NOT_FOUND)
        else:
            bank, _ = QuestionBank.objects.get_or_create(
                name=f"AI Bank — {doc.title[:140]}",
                defaults={"created_by": request.user, "competency_id": competency_id},
            )

        competency = Competency.objects.filter(id=competency_id).first() if competency_id else None
        result = generate_questions_from_document(
            document=doc,
            num_questions=num_questions,
            difficulty=difficulty,
            question_type=question_type,
            topic=topic or doc.title,
            competency_name=competency.name if competency else "Official Statistics",
            include_explanation=bool(request.data.get("include_explanation", True)),
            include_source=bool(request.data.get("include_source", True)),
            existing_questions=list(bank.questions.values_list("question_text", flat=True)),
        )

        saved_questions = []
        for q_data in result["questions"]:
            q = Question.objects.create(
                question_bank=bank,
                competency=competency or bank.competency,
                document=doc,
                question_type=q_data["question_type"],
                question_text=q_data["question"],
                difficulty=q_data["difficulty"],
                correct_answer=q_data["correct_answer"],
                explanation=q_data.get("explanation", ""),
                source_page=q_data.get("source_page"),
                topic=q_data.get("topic", topic or doc.title),
                created_by_ai=True,
                approval_status=Question.ApprovalStatus.PENDING,
                created_by=request.user,
            )
            for opt_key, opt_text in (q_data.get("options") or {}).items():
                QuestionOption.objects.create(
                    question=q, option_key=opt_key, option_text=opt_text, is_correct=(opt_key == q_data["correct_answer"])
                )
            saved_questions.append(q)

        LearningActivity.objects.create(
            employee=request.user,
            activity_type="questions_generated",
            title=f"Generated {len(saved_questions)} AI questions from {doc.title}",
            metadata={"document_id": doc.id, "question_bank_id": bank.id, "provider": result["provider"]},
        )
        return Response(
            {
                "question_bank_id": bank.id,
                "question_bank_name": bank.name,
                "generated_count": len(saved_questions),
                "provider": result["provider"],
                "model": result["model"],
                "used_fallback": result["used_fallback"],
                "message": result["message"],
                "questions": QuestionSerializer(saved_questions, many=True).data,
            },
            status=status.HTTP_201_CREATED,
        )


class RegenerateQuestionView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request):
        question = Question.objects.select_related("document", "competency", "question_bank").filter(id=request.data.get("question_id")).first()
        if not question:
            return Response({"detail": "Question not found."}, status=status.HTTP_404_NOT_FOUND)
        if not question.document:
            return Response({"detail": "Question is not linked to a source document."}, status=status.HTTP_400_BAD_REQUEST)

        result = generate_questions_from_document(
            document=question.document,
            num_questions=1,
            difficulty=question.difficulty,
            question_type=question.question_type,
            topic=question.topic or question.document.title,
            competency_name=question.competency.name if question.competency else "Official Statistics",
            existing_questions=list(question.question_bank.questions.values_list("question_text", flat=True)),
        )
        if not result["questions"]:
            return Response({"detail": "Could not regenerate a distinct question."}, status=status.HTTP_400_BAD_REQUEST)

        new_q = result["questions"][0]
        question.question_text = new_q["question"]
        question.correct_answer = new_q["correct_answer"]
        question.explanation = new_q.get("explanation", "")
        question.source_page = new_q.get("source_page")
        question.version += 1
        question.approval_status = Question.ApprovalStatus.PENDING
        question.save()

        question.options.all().delete()
        for opt_key, opt_text in (new_q.get("options") or {}).items():
            QuestionOption.objects.create(
                question=question, option_key=opt_key, option_text=opt_text, is_correct=(opt_key == new_q["correct_answer"])
            )
        return Response(QuestionSerializer(question).data)


class QuestionBankViewSet(viewsets.ModelViewSet):
    queryset = QuestionBank.objects.select_related("competency", "department").all()
    serializer_class = QuestionBankSerializer

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsAdmin()]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class QuestionViewSet(viewsets.ModelViewSet):
    queryset = Question.objects.select_related("competency", "document", "question_bank").prefetch_related("options").all()
    serializer_class = QuestionSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        qs = super().get_queryset()
        for param, field in (("question_bank", "question_bank_id"), ("approval_status", "approval_status"), ("competency", "competency_id")):
            val = self.request.query_params.get(param)
            if val:
                qs = qs.filter(**{field: val})
        return qs

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, approval_status=Question.ApprovalStatus.APPROVED)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        q = self.get_object()
        q.approval_status = Question.ApprovalStatus.APPROVED
        q.reviewed_by = request.user
        q.save()
        return Response(QuestionSerializer(q).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        q = self.get_object()
        q.approval_status = Question.ApprovalStatus.REJECTED
        q.reviewed_by = request.user
        q.save()
        return Response(QuestionSerializer(q).data)

    @action(detail=False, methods=["get"])
    def export_csv(self, request):
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="question_bank.csv"'
        writer = csv.writer(resp)
        writer.writerow(["ID", "Type", "Difficulty", "Competency", "Status", "Question", "Correct Answer", "Explanation", "Source Page"])
        for q in self.get_queryset():
            writer.writerow([q.id, q.question_type, q.difficulty, q.competency.name if q.competency else "", q.approval_status, q.question_text, q.correct_answer, q.explanation, q.source_page or ""])
        return resp


class AssessmentViewSet(viewsets.ModelViewSet):
    queryset = Assessment.objects.select_related("designation", "department").prefetch_related("assessment_questions").all()
    serializer_class = AssessmentSerializer

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve", "start", "submit", "results", "my_attempts") else [IsAdmin()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == "employee":
            profile = getattr(user, "profile", None)
            dept, desig = getattr(profile, "department", None), getattr(profile, "designation", None)
            qs = qs.filter(is_published=True).filter(
                Q(assigned_to=user)
                | (Q(department__isnull=True) & Q(designation__isnull=True) & Q(assigned_to__isnull=True))
                | (Q(department=dept) if dept else Q(pk__in=[]))
                | (Q(designation=desig) if desig else Q(pk__in=[]))
            ).distinct()
        return qs

    def perform_create(self, serializer):
        assessment = serializer.save(created_by=self.request.user)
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
        aq_items = list(assessment.assessment_questions.select_related("question__competency").prefetch_related("question__options"))
        if not aq_items:
            return Response({"detail": "This assessment has no questions yet."}, status=status.HTTP_400_BAD_REQUEST)
        if assessment.shuffle_questions:
            random.shuffle(aq_items)

        attempt = AssessmentAttempt.objects.create(
            assessment=assessment,
            employee=request.user,
            status=AssessmentAttempt.Status.IN_PROGRESS,
            total_marks=sum(item.marks for item in aq_items),
        )
        questions_payload = [{**QuestionStudentSerializer(item.question).data, "marks": item.marks} for item in aq_items]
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
        attempt = AssessmentAttempt.objects.filter(id=request.data.get("attempt_id"), assessment=assessment, employee=request.user).first()
        if not attempt:
            return Response({"detail": "Assessment attempt not found."}, status=status.HTTP_404_NOT_FOUND)
        if attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
            return Response(AssessmentAttemptSerializer(attempt).data)

        answers_map = request.data.get("answers", {})
        aq_items = list(assessment.assessment_questions.select_related("question__competency"))
        marks_obtained, total_marks, comp_stats = 0.0, 0.0, {}

        for item in aq_items:
            q = item.question
            total_marks += item.marks
            selected = str(answers_map.get(str(q.id), answers_map.get(q.id, "")) or "").strip()
            is_correct = (
                selected.lower() == q.correct_answer.strip().lower()
                if q.question_type == Question.QuestionType.FILL_BLANK
                else selected.upper() == q.correct_answer.strip().upper()
            )
            awarded = item.marks if is_correct else (-assessment.negative_marking if (selected and assessment.negative_marking > 0) else 0.0)
            marks_obtained += awarded

            AttemptAnswer.objects.update_or_create(
                attempt=attempt, question=q, defaults={"selected_answer": selected, "is_correct": is_correct, "marks_awarded": awarded}
            )
            if q.competency:
                st = comp_stats.setdefault(q.competency.id, {"competency": q.competency, "name": q.competency.name, "correct": 0, "total": 0})
                st["total"] += 1
                if is_correct:
                    st["correct"] += 1

        marks_obtained = max(0.0, marks_obtained)
        percentage = round((marks_obtained / total_marks) * 100.0, 2) if total_marks > 0 else 0.0

        breakdown = {}
        for cid, st in comp_stats.items():
            pct = round((st["correct"] / st["total"]) * 100.0, 2) if st["total"] else 0.0
            breakdown[str(cid)] = {"competency_id": cid, "competency_name": st["name"], "correct": st["correct"], "total": st["total"], "score": pct, "level": score_to_level(pct)}
            if assessment.updates_competency and assessment.assessment_type != Assessment.AssessmentType.PRACTICE:
                upsert_employee_competency(request.user, st["competency"], pct, source=assessment.assessment_type)

        attempt.status = AssessmentAttempt.Status.TIMED_OUT if request.data.get("timed_out") else AssessmentAttempt.Status.SUBMITTED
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
        attempts = AssessmentAttempt.objects.filter(assessment=self.get_object(), employee=request.user).prefetch_related(
            "answers__question__options", "answers__question__competency"
        )
        return Response(AssessmentAttemptSerializer(attempts, many=True).data)

    @action(detail=False, methods=["get"])
    def my_attempts(self, request):
        attempts = AssessmentAttempt.objects.filter(employee=request.user).select_related("assessment")[:25]
        return Response(AssessmentAttemptSerializer(attempts, many=True).data)
