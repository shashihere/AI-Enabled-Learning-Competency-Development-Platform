import csv
import io
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_engine.recommendation_engine import generate_recommendations_for_employee
from apps.accounts.permissions import IsAdmin
from apps.analytics.models import LearningActivity
from apps.competencies.models import Competency
from apps.competencies.services import get_employee_gap_report
from apps.learning.igot_sync import (
    apply_completion_records,
    extract_pdf_certificate_snippet,
    get_igot_sync_status,
    sync_from_official_igot_api,
)
from apps.learning.models import (
    Course,
    CourseCompetency,
    CourseEnrollment,
    IGOTCourse,
    LearningPath,
    LearningPathItem,
)
from apps.learning.serializers import (
    CourseEnrollmentSerializer,
    CourseSerializer,
    IGOTCourseSerializer,
    LearningPathSerializer,
    LearningPathVerificationSerializer,
)
from apps.notifications.models import Notification

User = get_user_model()


class CourseViewSet(viewsets.ModelViewSet):
    queryset = Course.objects.prefetch_related("course_competencies__competency").all()
    serializer_class = CourseSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdmin()]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=False, methods=["post"], permission_classes=[IsAdmin])
    def import_csv(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response({"detail": "CSV file is required."}, status=status.HTTP_400_BAD_REQUEST)
        decoded = file_obj.read().decode("utf-8", errors="ignore")
        reader = csv.DictReader(io.StringIO(decoded))
        created_count = 0
        for row in reader:
            title = (row.get("title") or "").strip()
            if not title:
                continue
            course, created = Course.objects.get_or_create(
                title=title,
                defaults={
                    "description": row.get("description", ""),
                    "provider": row.get("provider", "Internal Training"),
                    "course_url": row.get("course_url", ""),
                    "duration_hours": float(row.get("duration_hours") or 2.0),
                    "difficulty": (row.get("difficulty") or "beginner").lower(),
                    "language": row.get("language", "English"),
                    "created_by": request.user,
                },
            )
            if created:
                created_count += 1
            comp_code = (row.get("competency_code") or "").strip()
            if comp_code:
                comp = Competency.objects.filter(code__iexact=comp_code).first()
                if comp:
                    CourseCompetency.objects.get_or_create(course=course, competency=comp)
        return Response({"imported": created_count})


class IGOTCourseViewSet(viewsets.ModelViewSet):
    queryset = IGOTCourse.objects.prefetch_related("competencies").all()
    serializer_class = IGOTCourseSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdmin()]

    def get_queryset(self):
        qs = super().get_queryset()
        q = self.request.query_params.get("q", "").strip()
        difficulty = self.request.query_params.get("difficulty", "").strip()
        competency_id = self.request.query_params.get("competency", "").strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))
        if difficulty:
            qs = qs.filter(difficulty__iexact=difficulty)
        if competency_id:
            qs = qs.filter(competencies__id=competency_id)
        return qs.distinct()


class PersonalizedRecommendationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        gap_report = get_employee_gap_report(request.user)
        recs = generate_recommendations_for_employee(request.user, gap_report["competencies"], limit=12)
        return Response(
            {
                "designation": gap_report["designation"],
                "skills_below_target": gap_report["skills_below_target"],
                "recommendations": recs,
                "formula": "R = 0.40*G + 0.25*C + 0.15*D + 0.10*P + 0.10*H",
            }
        )


class LearningPathViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LearningPathSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return LearningPath.objects.filter(employee=self.request.user).prefetch_related(
            "items__course", "items__igot_course", "items__competency"
        )

    @action(detail=False, methods=["post"])
    def generate(self, request):
        gap_report = get_employee_gap_report(request.user)
        recs = generate_recommendations_for_employee(request.user, gap_report["competencies"], limit=6)
        if not recs:
            return Response({"detail": "No courses available to generate a learning path."}, status=status.HTTP_400_BAD_REQUEST)

        LearningPath.objects.filter(employee=request.user, status=LearningPath.Status.ACTIVE).update(
            status=LearningPath.Status.ARCHIVED
        )
        path_obj = LearningPath.objects.create(
            employee=request.user,
            title=f"Personalized Learning Path — {gap_report['designation']}",
            description="Generated from competency gap analysis combining internal courses and iGOT Karmayogi resources.",
        )
        for idx, rec in enumerate(recs, start=1):
            LearningPathItem.objects.create(
                learning_path=path_obj,
                course_id=rec["course_id"],
                igot_course_id=rec["igot_course_id"],
                competency_id=rec["competency_id"],
                priority_order=idx,
                recommendation_score=rec["recommendation_score"],
            )

        Notification.objects.create(
            user=request.user,
            notification_type=Notification.NotificationType.RECOMMENDATION,
            title="New Personalized Learning Path Ready",
            message=f"{len(recs)} courses prioritized for your competency gaps.",
            link="/recommendations",
        )
        return Response(LearningPathSerializer(path_obj).data, status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=["post"],
        url_path="submit-proof",
        parser_classes=[MultiPartParser, FormParser, JSONParser],
    )
    def submit_proof(self, request, pk=None):
        path_obj = self.get_object()
        item_id = request.data.get("item_id")
        item = path_obj.items.filter(id=item_id).first()
        if not item:
            return Response({"detail": "Learning path item not found."}, status=status.HTTP_404_NOT_FOUND)

        cert_file = request.FILES.get("certificate_file")
        cert_id = (request.data.get("certificate_id") or "").strip()
        notes = (request.data.get("verification_notes") or "").strip()

        if not cert_file and not cert_id:
            return Response(
                {"detail": "Please upload a completion certificate file or enter a certificate ID."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if cert_file:
            ext = Path(cert_file.name).suffix.lower()
            allowed = getattr(settings, "ALLOWED_CERTIFICATE_EXTENSIONS", {".pdf", ".png", ".jpg", ".jpeg"})
            if ext not in allowed:
                return Response(
                    {"detail": f"Unsupported certificate file '{ext}'. Allowed: {', '.join(sorted(allowed))}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if cert_file.size > 10 * 1024 * 1024:
                return Response({"detail": "Certificate file must be under 10 MB."}, status=status.HTTP_400_BAD_REQUEST)
            item.certificate_file = cert_file

        item.certificate_id = cert_id
        item.verification_notes = notes
        item.completion_status = LearningPathItem.CompletionStatus.PENDING_VERIFICATION
        item.verification_source = "certificate_upload"
        item.submitted_at = timezone.now()
        item.is_completed = False
        item.save()

        if item.certificate_file and item.certificate_file.name.lower().endswith(".pdf"):
            item.extracted_certificate_text = extract_pdf_certificate_snippet(item.certificate_file.path)
            item.save(update_fields=["extracted_certificate_text"])

        course_title = item.course.title if item.course else (item.igot_course.title if item.igot_course else "Course")
        for admin_user in User.objects.filter(role="admin", is_active=True):
            Notification.objects.create(
                user=admin_user,
                notification_type=Notification.NotificationType.COURSE_REMINDER,
                title=f"Certificate Verification Pending: {request.user.username}",
                message=f"{request.user.username} submitted completion proof for {course_title}.",
                link="/admin/verifications",
            )

        fresh_path = LearningPath.objects.prefetch_related(
            "items__course", "items__igot_course", "items__competency"
        ).get(pk=path_obj.pk)
        return Response(LearningPathSerializer(fresh_path).data)

    @action(detail=True, methods=["post"], url_path="complete-item")
    def complete_item(self, request, pk=None):
        """Require prior verification or inline certificate proof before marking a path item complete."""
        path_obj = self.get_object()
        item_id = request.data.get("item_id")
        item = path_obj.items.filter(id=item_id).first()
        if not item:
            return Response({"detail": "Learning path item not found."}, status=status.HTTP_404_NOT_FOUND)
        if item.completion_status != LearningPathItem.CompletionStatus.VERIFIED:
            return Response(
                {
                    "detail": "Certificate proof and Admin verification (or iGOT API sync) are required before completion."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        item.is_completed = True
        item.completed_at = item.completed_at or timezone.now()
        item.save()
        if not path_obj.items.filter(is_completed=False).exists():
            path_obj.status = LearningPath.Status.COMPLETED
            path_obj.save()
        fresh_path = LearningPath.objects.prefetch_related(
            "items__course", "items__igot_course", "items__competency"
        ).get(pk=path_obj.pk)
        return Response(LearningPathSerializer(fresh_path).data)


class LearningVerificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LearningPathVerificationSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        qs = LearningPathItem.objects.select_related(
            "learning_path__employee",
            "course",
            "igot_course",
            "competency",
            "verified_by",
        ).exclude(completion_status=LearningPathItem.CompletionStatus.NOT_STARTED)
        status_filter = self.request.query_params.get("status", "").strip()
        if status_filter:
            qs = qs.filter(completion_status=status_filter)
        return qs.order_by("-submitted_at", "-id")

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        item = self.get_object()
        now = timezone.now()
        notes = (request.data.get("verification_notes") or "").strip()
        item.completion_status = LearningPathItem.CompletionStatus.VERIFIED
        item.is_completed = True
        item.verified_by = request.user
        item.verified_at = now
        item.completed_at = now
        if notes:
            item.verification_notes = notes
        item.save()

        # Sync parent LearningPath completion status
        lp = item.learning_path
        if not lp.items.filter(is_completed=False).exists():
            lp.status = LearningPath.Status.COMPLETED
            lp.save()

        # Sync CourseEnrollment as completed & verified
        employee = lp.employee
        if item.course:
            CourseEnrollment.objects.update_or_create(
                employee=employee,
                course=item.course,
                defaults={
                    "status": CourseEnrollment.Status.COMPLETED,
                    "progress_percent": 100.0,
                    "certificate_id": item.certificate_id,
                    "verification_status": CourseEnrollment.VerificationStatus.VERIFIED,
                    "sync_source": "admin_verified",
                    "completed_at": now,
                },
            )
        elif item.igot_course:
            CourseEnrollment.objects.update_or_create(
                employee=employee,
                igot_course=item.igot_course,
                defaults={
                    "status": CourseEnrollment.Status.COMPLETED,
                    "progress_percent": 100.0,
                    "certificate_id": item.certificate_id,
                    "verification_status": CourseEnrollment.VerificationStatus.VERIFIED,
                    "sync_source": "admin_verified",
                    "completed_at": now,
                },
            )

        course_title = item.course.title if item.course else (item.igot_course.title if item.igot_course else "Course")
        LearningActivity.objects.create(
            employee=employee,
            activity_type="course_completed",
            title=f"Verified completion: {course_title}",
            metadata={"path_item_id": item.id, "verified_by": request.user.username},
        )
        Notification.objects.create(
            user=employee,
            notification_type=Notification.NotificationType.TARGET_ACHIEVED,
            title=f"Certificate Verified: {course_title}",
            message=f"Admin approved your completion proof for {course_title}.",
            link="/recommendations",
        )
        return Response(LearningPathVerificationSerializer(item).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        item = self.get_object()
        notes = (request.data.get("verification_notes") or "Certificate proof could not be verified.").strip()
        item.completion_status = LearningPathItem.CompletionStatus.REJECTED
        item.is_completed = False
        item.verified_by = request.user
        item.verified_at = timezone.now()
        item.verification_notes = notes
        item.save()

        course_title = item.course.title if item.course else (item.igot_course.title if item.igot_course else "Course")
        Notification.objects.create(
            user=item.learning_path.employee,
            notification_type=Notification.NotificationType.COURSE_REMINDER,
            title=f"Certificate Rejected: {course_title}",
            message=f"Reason: {notes}. Please re-upload valid completion proof.",
            link="/recommendations",
        )
        return Response(LearningPathVerificationSerializer(item).data)


class IGOTSyncView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(get_igot_sync_status())

    def post(self, request):
        records = request.data.get("records")
        if records is not None:
            if request.user.role != "admin" and not request.user.is_superuser:
                return Response({"detail": "Only Admin can import bulk iGOT completion records."}, status=status.HTTP_403_FORBIDDEN)
            if not isinstance(records, list):
                return Response({"detail": "'records' must be a JSON array."}, status=status.HTTP_400_BAD_REQUEST)
            result = apply_completion_records(records, source="igot_json_import")
            return Response(
                {
                    "configured": get_igot_sync_status()["configured"],
                    **result,
                    "detail": f"Imported {result['synced_count']} completion record(s).",
                }
            )

        target_user = None if (request.user.role == "admin" or request.user.is_superuser) else request.user
        result = sync_from_official_igot_api(user=target_user)
        return Response(result)


class EnrollCourseView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        enrollments = CourseEnrollment.objects.filter(employee=request.user).select_related("course", "igot_course")
        return Response(CourseEnrollmentSerializer(enrollments, many=True).data)

    def post(self, request):
        course_id = request.data.get("course_id")
        igot_course_id = request.data.get("igot_course_id")
        if not course_id and not igot_course_id:
            return Response({"detail": "Provide course_id or igot_course_id."}, status=status.HTTP_400_BAD_REQUEST)

        defaults = {"status": CourseEnrollment.Status.IN_PROGRESS, "progress_percent": 10.0}
        if course_id:
            enrollment, _ = CourseEnrollment.objects.get_or_create(
                employee=request.user, course_id=course_id, defaults=defaults
            )
            title = enrollment.course.title
        else:
            enrollment, _ = CourseEnrollment.objects.get_or_create(
                employee=request.user, igot_course_id=igot_course_id, defaults=defaults
            )
            title = enrollment.igot_course.title

        LearningActivity.objects.create(
            employee=request.user,
            activity_type="course_enrolled",
            title=f"Enrolled in {title}",
            metadata={"enrollment_id": enrollment.id},
        )
        return Response(CourseEnrollmentSerializer(enrollment).data, status=status.HTTP_201_CREATED)

    def patch(self, request):
        enrollment_id = request.data.get("enrollment_id")
        progress = float(request.data.get("progress_percent", 100))
        enrollment = CourseEnrollment.objects.filter(id=enrollment_id, employee=request.user).first()
        if not enrollment:
            return Response({"detail": "Enrollment not found."}, status=status.HTTP_404_NOT_FOUND)

        enrollment.progress_percent = min(100.0, max(0.0, progress))
        if enrollment.progress_percent >= 100.0:
            enrollment.status = CourseEnrollment.Status.COMPLETED
            enrollment.completed_at = timezone.now()
            title = enrollment.course.title if enrollment.course else enrollment.igot_course.title
            LearningActivity.objects.create(
                employee=request.user,
                activity_type="course_completed",
                title=f"Completed {title}",
                metadata={"enrollment_id": enrollment.id},
            )
        else:
            enrollment.status = CourseEnrollment.Status.IN_PROGRESS
        enrollment.save()
        return Response(CourseEnrollmentSerializer(enrollment).data)
