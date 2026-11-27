from django.conf import settings
from django.db import models


class Notification(models.Model):
    class NotificationType(models.TextChoices):
        RECOMMENDATION = "recommendation", "New Recommendation"
        ASSESSMENT_ASSIGNED = "assessment_assigned", "Assessment Assigned"
        DEADLINE = "deadline", "Deadline Approaching"
        COURSE_REMINDER = "course_reminder", "Course Reminder"
        MATERIAL_UPLOADED = "material_uploaded", "Material Uploaded"
        RESULT_PUBLISHED = "result_published", "Result Published"
        TARGET_ACHIEVED = "target_achieved", "Competency Target Achieved"
        SYSTEM = "system", "System"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        default=NotificationType.SYSTEM,
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
