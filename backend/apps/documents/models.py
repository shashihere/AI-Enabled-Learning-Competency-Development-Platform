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
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="uploaded_documents",
    )
    department = models.ForeignKey(
        "organization.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
    )
    file = models.FileField(upload_to="learning_documents/")
    file_type = models.CharField(max_length=20)
    file_size = models.PositiveIntegerField(default=0)
    page_count = models.PositiveIntegerField(default=0)
    processing_status = models.CharField(
        max_length=30,
        choices=ProcessingStatus.choices,
        default=ProcessingStatus.PENDING,
        db_index=True,
    )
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
    embedding_json = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["document", "chunk_index"]
        unique_together = ("document", "chunk_index")


class DocumentTopic(models.Model):
    document = models.ForeignKey(LearningDocument, on_delete=models.CASCADE, related_name="topics")
    title = models.CharField(max_length=255)
    summary = models.TextField(blank=True)
    keywords = models.JSONField(default=list, blank=True)
    suggested_competency = models.ForeignKey(
        "competencies.Competency",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    page_range = models.CharField(max_length=50, blank=True)

    def __str__(self):
        return f"{self.document.title} - {self.title}"
