from django.conf import settings
from django.db import models


class LearningActivity(models.Model):
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="learning_activities",
    )
    activity_type = models.CharField(max_length=60, db_index=True)
    title = models.CharField(max_length=255)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class CompetencyProgress(models.Model):
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="competency_history",
    )
    competency = models.ForeignKey(
        "competencies.Competency",
        on_delete=models.CASCADE,
        related_name="progress_history",
    )
    score = models.FloatField(default=0.0)
    level = models.PositiveSmallIntegerField(default=1)
    source = models.CharField(max_length=50, default="assessment")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["recorded_at"]
        indexes = [
            models.Index(fields=["employee", "recorded_at"]),
        ]
