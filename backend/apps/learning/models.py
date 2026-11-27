from django.conf import settings
from django.db import models


class Course(models.Model):
    class Difficulty(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    provider = models.CharField(max_length=120, default="Internal Training")
    course_url = models.URLField(blank=True)
    duration_hours = models.FloatField(default=2.0)
    difficulty = models.CharField(
        max_length=20,
        choices=Difficulty.choices,
        default=Difficulty.BEGINNER,
    )
    language = models.CharField(max_length=50, default="English")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_courses",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title


class CourseCompetency(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="course_competencies")
    competency = models.ForeignKey(
        "competencies.Competency",
        on_delete=models.CASCADE,
        related_name="mapped_courses",
    )
    target_level = models.PositiveSmallIntegerField(default=3)
    relevance_weight = models.FloatField(default=1.0)

    class Meta:
        unique_together = ("course", "competency")

    def __str__(self):
        return f"{self.course.title} -> {self.competency.name}"


class IGOTCourse(models.Model):
    """Sample/Adapter model for iGOT Karmayogi external learning resources."""

    course_id = models.CharField(max_length=80, unique=True)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    provider = models.CharField(max_length=120, default="iGOT Karmayogi")
    course_url = models.URLField(max_length=500)
    duration_hours = models.FloatField(default=3.0)
    language = models.CharField(max_length=50, default="English")
    difficulty = models.CharField(max_length=20, default="intermediate")
    competency_tags = models.JSONField(default=list, blank=True)
    competencies = models.ManyToManyField(
        "competencies.Competency",
        blank=True,
        related_name="igot_courses",
    )
    is_sample_catalog = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return f"[iGOT] {self.title}"


class LearningPath(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        ARCHIVED = "archived", "Archived"

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="learning_paths",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.employee.username}: {self.title}"


class LearningPathItem(models.Model):
    class CompletionStatus(models.TextChoices):
        NOT_STARTED = "not_started", "Not Started"
        PENDING_VERIFICATION = "pending_verification", "Pending Verification"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    learning_path = models.ForeignKey(LearningPath, on_delete=models.CASCADE, related_name="items")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True)
    igot_course = models.ForeignKey(IGOTCourse, on_delete=models.CASCADE, null=True, blank=True)
    competency = models.ForeignKey(
        "competencies.Competency",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    priority_order = models.PositiveSmallIntegerField(default=1)
    recommendation_score = models.FloatField(default=0.0)
    is_completed = models.BooleanField(default=False)
    completion_status = models.CharField(
        max_length=30,
        choices=CompletionStatus.choices,
        default=CompletionStatus.NOT_STARTED,
        db_index=True,
    )
    certificate_file = models.FileField(upload_to="certificates/", null=True, blank=True)
    certificate_id = models.CharField(max_length=120, blank=True)
    extracted_certificate_text = models.TextField(blank=True)
    verification_notes = models.TextField(blank=True)
    verification_source = models.CharField(max_length=40, default="certificate_upload")
    submitted_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_path_items",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["priority_order"]


class CourseEnrollment(models.Model):
    class Status(models.TextChoices):
        ENROLLED = "enrolled", "Enrolled"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"

    class VerificationStatus(models.TextChoices):
        NONE = "none", "None"
        PENDING = "pending", "Pending Verification"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    course = models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True, related_name="enrollments")
    igot_course = models.ForeignKey(
        IGOTCourse, on_delete=models.CASCADE, null=True, blank=True, related_name="enrollments"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ENROLLED)
    progress_percent = models.FloatField(default=0.0)
    certificate_file = models.FileField(upload_to="certificates/", null=True, blank=True)
    certificate_id = models.CharField(max_length=120, blank=True)
    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.NONE,
    )
    sync_source = models.CharField(max_length=40, default="manual")
    enrolled_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-enrolled_at"]
