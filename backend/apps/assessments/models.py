from django.conf import settings
from django.db import models


class LearningDocument(models.Model):
    class ProcessingStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="uploaded_documents")
    department = models.ForeignKey("accounts.Department", on_delete=models.SET_NULL, null=True, blank=True, related_name="documents")
    file = models.FileField(upload_to="learning_documents/")
    file_type = models.CharField(max_length=20)
    file_size = models.PositiveIntegerField(default=0)
    page_count = models.PositiveIntegerField(default=0)
    processing_status = models.CharField(max_length=30, choices=ProcessingStatus.choices, default=ProcessingStatus.PENDING, db_index=True)
    processing_message = models.TextField(blank=True)
    extracted_text = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} ({self.file_type})"


class DocumentChunk(models.Model):
    document = models.ForeignKey(LearningDocument, on_delete=models.CASCADE, related_name="chunks")
    chunk_index = models.PositiveIntegerField()
    page_number = models.PositiveIntegerField(default=1)
    content = models.TextField()
    token_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["document", "chunk_index"]
        unique_together = ("document", "chunk_index")


class DocumentTopic(models.Model):
    document = models.ForeignKey(LearningDocument, on_delete=models.CASCADE, related_name="topics")
    title = models.CharField(max_length=255)
    summary = models.TextField(blank=True)
    keywords = models.JSONField(default=list, blank=True)
    suggested_competency = models.ForeignKey("competencies.Competency", on_delete=models.SET_NULL, null=True, blank=True)
    page_range = models.CharField(max_length=50, blank=True)

    def __str__(self):
        return f"{self.document.title} - {self.title}"


class QuestionBank(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    competency = models.ForeignKey("competencies.Competency", on_delete=models.SET_NULL, null=True, blank=True, related_name="question_banks")
    department = models.ForeignKey("accounts.Department", on_delete=models.SET_NULL, null=True, blank=True, related_name="question_banks")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="question_banks")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class Question(models.Model):
    class QuestionType(models.TextChoices):
        MCQ = "mcq", "Multiple Choice"
        TRUE_FALSE = "true_false", "True / False"
        FILL_BLANK = "fill_blank", "Fill in the Blank"

    class Difficulty(models.TextChoices):
        EASY = "easy", "Easy"
        MEDIUM = "medium", "Medium"
        HARD = "hard", "Hard"

    class ApprovalStatus(models.TextChoices):
        PENDING = "pending", "Pending Review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    question_bank = models.ForeignKey(QuestionBank, on_delete=models.CASCADE, related_name="questions")
    competency = models.ForeignKey("competencies.Competency", on_delete=models.SET_NULL, null=True, blank=True, related_name="questions")
    document = models.ForeignKey(LearningDocument, on_delete=models.SET_NULL, null=True, blank=True, related_name="generated_questions")
    question_type = models.CharField(max_length=20, choices=QuestionType.choices, default=QuestionType.MCQ)
    question_text = models.TextField()
    difficulty = models.CharField(max_length=20, choices=Difficulty.choices, default=Difficulty.MEDIUM)
    correct_answer = models.TextField()
    explanation = models.TextField(blank=True)
    source_page = models.PositiveIntegerField(null=True, blank=True)
    topic = models.CharField(max_length=200, blank=True)
    created_by_ai = models.BooleanField(default=False)
    approval_status = models.CharField(max_length=20, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING, db_index=True)
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_questions")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_questions")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["approval_status", "competency"])]

    def __str__(self):
        return f"[{self.question_type}] {self.question_text[:60]}"


class QuestionOption(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="options")
    option_key = models.CharField(max_length=5)
    option_text = models.TextField()
    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ["option_key"]
        unique_together = ("question", "option_key")


class Assessment(models.Model):
    class AssessmentType(models.TextChoices):
        BASELINE = "baseline", "Baseline Assessment"
        PRACTICE = "practice", "Practice Quiz"
        TRAINING = "training", "Training Assessment"
        COMPREHENSIVE = "comprehensive", "Comprehensive Assessment"
        POST_TRAINING = "post_training", "Post-Training Assessment"

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    assessment_type = models.CharField(max_length=20, choices=AssessmentType.choices, default=AssessmentType.TRAINING)
    designation = models.ForeignKey("accounts.Designation", on_delete=models.SET_NULL, null=True, blank=True, related_name="assessments")
    department = models.ForeignKey("accounts.Department", on_delete=models.SET_NULL, null=True, blank=True, related_name="assessments")
    time_limit_minutes = models.PositiveIntegerField(default=30)
    passing_score = models.FloatField(default=60.0)
    negative_marking = models.FloatField(default=0.0)
    shuffle_questions = models.BooleanField(default=True)
    show_results_immediately = models.BooleanField(default=True)
    updates_competency = models.BooleanField(default=True)
    is_published = models.BooleanField(default=True)
    due_date = models.DateTimeField(null=True, blank=True)
    assigned_to = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="assigned_assessments")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_assessments")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} ({self.assessment_type})"


class AssessmentQuestion(models.Model):
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="assessment_questions")
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="in_assessments")
    order = models.PositiveIntegerField(default=1)
    marks = models.FloatField(default=1.0)

    class Meta:
        ordering = ["order"]
        unique_together = ("assessment", "question")


class AssessmentAttempt(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In Progress"
        SUBMITTED = "submitted", "Submitted"
        TIMED_OUT = "timed_out", "Timed Out"

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="attempts")
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="assessment_attempts")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.IN_PROGRESS)
    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    total_marks = models.FloatField(default=0.0)
    marks_obtained = models.FloatField(default=0.0)
    percentage = models.FloatField(default=0.0)
    competency_breakdown = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-started_at"]


class AttemptAnswer(models.Model):
    attempt = models.ForeignKey(AssessmentAttempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_answer = models.TextField(blank=True)
    is_correct = models.BooleanField(default=False)
    marks_awarded = models.FloatField(default=0.0)
    marked_for_review = models.BooleanField(default=False)

    class Meta:
        unique_together = ("attempt", "question")
