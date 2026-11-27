from rest_framework import serializers

from apps.organization.models import Department, Designation


class DepartmentSerializer(serializers.ModelSerializer):
    employee_count = serializers.IntegerField(source="employees.count", read_only=True)

    class Meta:
        model = Department
        fields = ["id", "name", "code", "description", "is_active", "employee_count", "created_at"]


class DesignationSerializer(serializers.ModelSerializer):
    employee_count = serializers.IntegerField(source="employees.count", read_only=True)

    class Meta:
        model = Designation
        fields = ["id", "title", "code", "grade_level", "description", "is_active", "employee_count", "created_at"]
