from django.conf import settings
from django.db import models


class CompetencyCategory(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Competency Categories"

    def __str__(self):
        return self.name


class Competency(models.Model):
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=40, unique=True)
    description = models.TextField(blank=True)
    category = models.ForeignKey(CompetencyCategory, on_delete=models.CASCADE, related_name="competencies")
    max_level = models.PositiveSmallIntegerField(default=5)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category__name", "name"]
        verbose_name_plural = "Competencies"

    def __str__(self):
        return f"{self.name} ({self.category.name})"


class RoleCompetency(models.Model):
    designation = models.ForeignKey("accounts.Designation", on_delete=models.CASCADE, related_name="role_competencies")
    competency = models.ForeignKey(Competency, on_delete=models.CASCADE, related_name="role_requirements")
    required_level = models.PositiveSmallIntegerField(default=3)
    importance_weight = models.FloatField(default=1.0)

    class Meta:
        unique_together = ("designation", "competency")
        ordering = ["-importance_weight", "competency__name"]

    def __str__(self):
        return f"{self.designation.title} -> {self.competency.name} (L{self.required_level})"


class EmployeeCompetency(models.Model):
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="competencies")
    competency = models.ForeignKey(Competency, on_delete=models.CASCADE, related_name="employee_scores")
    current_level = models.PositiveSmallIntegerField(default=1)
    score = models.FloatField(default=0.0)
    assessment_source = models.CharField(max_length=50, default="baseline")
    last_assessed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("employee", "competency")
        indexes = [models.Index(fields=["employee", "competency"])]

    def __str__(self):
        return f"{self.employee.username} - {self.competency.name}: L{self.current_level} ({self.score:.1f}%)"


class LearningActivity(models.Model):
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="learning_activities")
    activity_type = models.CharField(max_length=60, db_index=True)
    title = models.CharField(max_length=255)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class CompetencyProgress(models.Model):
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="competency_history")
    competency = models.ForeignKey(Competency, on_delete=models.CASCADE, related_name="progress_history")
    score = models.FloatField(default=0.0)
    level = models.PositiveSmallIntegerField(default=1)
    source = models.CharField(max_length=50, default="assessment")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["recorded_at"]
        indexes = [models.Index(fields=["employee", "recorded_at"])]
