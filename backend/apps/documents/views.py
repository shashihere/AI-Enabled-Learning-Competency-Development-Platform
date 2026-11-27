from pathlib import Path

from django.conf import settings
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_engine.competency_mapper import match_competency_for_text
from ai_engine.document_rag import chunk_pages, embed_and_index_chunks, extract_pages_from_file
from ai_engine.quiz_generator import generate_questions_from_document
from ai_engine.topic_extractor import extract_topics_from_text
from apps.accounts.permissions import IsAdmin
from apps.analytics.models import LearningActivity
from apps.assessments.models import Question, QuestionBank, QuestionOption
from apps.assessments.serializers import QuestionSerializer
from apps.competencies.models import Competency
from apps.documents.models import DocumentChunk, DocumentTopic, LearningDocument
from apps.documents.serializers import LearningDocumentSerializer
from apps.notifications.models import Notification


def process_learning_document(doc: LearningDocument) -> None:
    """Extract text, chunk pages, compute embeddings/FAISS index, and extract topics."""
    doc.processing_status = LearningDocument.ProcessingStatus.PROCESSING
    doc.save(update_fields=["processing_status"])
    try:
        pages, full_text = extract_pages_from_file(doc.file.path, doc.file_type)
        doc.extracted_text = full_text
        doc.page_count = len(pages)

        chunks = chunk_pages(pages)
        indexed_chunks = embed_and_index_chunks(doc.id, chunks)

        doc.chunks.all().delete()
        DocumentChunk.objects.bulk_create(
            [
                DocumentChunk(
                    document=doc,
                    chunk_index=c["chunk_index"],
                    page_number=c["page_number"],
                    content=c["content"],
                    token_count=c["token_count"],
                    embedding_json=c.get("embedding_json", []),
                )
                for c in indexed_chunks
            ]
        )
        doc.processing_status = LearningDocument.ProcessingStatus.COMPLETED
        doc.processing_message = f"Extracted {len(pages)} pages and {len(indexed_chunks)} chunks."
        doc.save()
    except Exception as exc:
        doc.processing_status = LearningDocument.ProcessingStatus.FAILED
        doc.processing_message = str(exc)
        doc.save()


class LearningDocumentViewSet(viewsets.ModelViewSet):
    queryset = LearningDocument.objects.select_related("uploaded_by", "department").prefetch_related("topics").all()
    serializer_class = LearningDocumentSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve", "status"):
            return [IsAuthenticated()]
        return [IsAdmin()]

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

        max_bytes = getattr(settings, "MAX_UPLOAD_SIZE_MB", 20) * 1024 * 1024
        if file_obj.size > max_bytes:
            return Response({"detail": "File exceeds maximum allowed size (20 MB)."}, status=status.HTTP_400_BAD_REQUEST)

        title = (request.data.get("title") or Path(file_obj.name).stem).strip()
        description = request.data.get("description", "")
        department_id = request.data.get("department") or None

        doc = LearningDocument.objects.create(
            title=title,
            description=description,
            uploaded_by=request.user,
            department_id=department_id,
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
        doc_id = request.data.get("document_id")
        doc = LearningDocument.objects.filter(id=doc_id).first()
        if not doc:
            return Response({"detail": "Document not found."}, status=status.HTTP_404_NOT_FOUND)
        if not doc.extracted_text:
            process_learning_document(doc)

        result = extract_topics_from_text(doc.extracted_text, doc.title)
        competencies = Competency.objects.select_related("category").filter(is_active=True)
        doc.topics.all().delete()
        created_topics = []
        for t in result["topics"]:
            matched_comp = match_competency_for_text(
                f"{t.get('title', '')} {t.get('summary', '')}", competencies
            )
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
    throttle_scope = "ai"

    def post(self, request):
        doc_id = request.data.get("document_id")
        question_bank_id = request.data.get("question_bank_id")
        competency_id = request.data.get("competency_id")
        num_questions = int(request.data.get("num_questions", 5))
        num_questions = max(1, min(50, num_questions))
        difficulty = (request.data.get("difficulty") or "medium").lower()
        question_type = (request.data.get("question_type") or "mcq").lower()
        topic = (request.data.get("topic") or "").strip()
        include_explanation = bool(request.data.get("include_explanation", True))
        include_source = bool(request.data.get("include_source", True))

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
        comp_name = competency.name if competency else "Official Statistics"

        existing_texts = list(bank.questions.values_list("question_text", flat=True))
        result = generate_questions_from_document(
            document=doc,
            num_questions=num_questions,
            difficulty=difficulty,
            question_type=question_type,
            topic=topic or doc.title,
            competency_name=comp_name,
            include_explanation=include_explanation,
            include_source=include_source,
            existing_questions=existing_texts,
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
                    question=q,
                    option_key=opt_key,
                    option_text=opt_text,
                    is_correct=(opt_key == q_data["correct_answer"]),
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
        question_id = request.data.get("question_id")
        question = Question.objects.select_related("document", "competency", "question_bank").filter(id=question_id).first()
        if not question:
            return Response({"detail": "Question not found."}, status=status.HTTP_404_NOT_FOUND)
        if not question.document:
            return Response({"detail": "This question is not linked to a source document."}, status=status.HTTP_400_BAD_REQUEST)

        existing = list(question.question_bank.questions.values_list("question_text", flat=True))
        result = generate_questions_from_document(
            document=question.document,
            num_questions=1,
            difficulty=question.difficulty,
            question_type=question.question_type,
            topic=question.topic or question.document.title,
            competency_name=question.competency.name if question.competency else "Official Statistics",
            include_explanation=True,
            include_source=True,
            existing_questions=existing,
        )
        if not result["questions"]:
            return Response({"detail": "Could not regenerate a distinct question from document."}, status=status.HTTP_400_BAD_REQUEST)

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
                question=question,
                option_key=opt_key,
                option_text=opt_text,
                is_correct=(opt_key == new_q["correct_answer"]),
            )
        return Response(QuestionSerializer(question).data)
