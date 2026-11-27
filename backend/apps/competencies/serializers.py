from rest_framework import serializers

from apps.competencies.models import (
    Competency,
    CompetencyCategory,
    EmployeeCompetency,
    RoleCompetency,
)


class CompetencyCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetencyCategory
        fields = ["id", "name", "description", "created_at"]


class CompetencySerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Competency
        fields = [
            "id",
            "name",
            "code",
            "description",
            "category",
            "category_name",
            "max_level",
            "is_active",
            "created_at",
        ]


class RoleCompetencySerializer(serializers.ModelSerializer):
    designation_title = serializers.CharField(source="designation.title", read_only=True)
    competency_name = serializers.CharField(source="competency.name", read_only=True)

    class Meta:
        model = RoleCompetency
        fields = [
            "id",
            "designation",
            "designation_title",
            "competency",
            "competency_name",
            "required_level",
            "importance_weight",
        ]


class EmployeeCompetencySerializer(serializers.ModelSerializer):
    competency_name = serializers.CharField(source="competency.name", read_only=True)
    category_name = serializers.CharField(source="competency.category.name", read_only=True)

    class Meta:
        model = EmployeeCompetency
        fields = [
            "id",
            "competency",
            "competency_name",
            "category_name",
            "current_level",
            "score",
            "assessment_source",
            "last_assessed_at",
        ]
