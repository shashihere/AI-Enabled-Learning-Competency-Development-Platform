from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.accounts.models import Department, Designation, EmployeeProfile, Notification

User = get_user_model()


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


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "notification_type", "title", "message", "link", "is_read", "created_at"]


class EmployeeProfileSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    designation_title = serializers.CharField(source="designation.title", read_only=True)

    class Meta:
        model = EmployeeProfile
        fields = [
            "department",
            "department_name",
            "designation",
            "designation_title",
            "location",
            "years_of_experience",
            "date_of_joining",
            "bio",
            "updated_at",
        ]


class UserSerializer(serializers.ModelSerializer):
    profile = EmployeeProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "employee_code",
            "phone",
            "is_active",
            "date_joined",
            "profile",
        ]
        read_only_fields = ["id", "date_joined"]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(), required=False, allow_null=True, write_only=True
    )
    designation = serializers.PrimaryKeyRelatedField(
        queryset=Designation.objects.all(), required=False, allow_null=True, write_only=True
    )
    location = serializers.CharField(required=False, allow_blank=True, write_only=True)

    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "password",
            "first_name",
            "last_name",
            "employee_code",
            "phone",
            "department",
            "designation",
            "location",
        ]

    def create(self, validated_data):
        department = validated_data.pop("department", None)
        designation = validated_data.pop("designation", None)
        location = validated_data.pop("location", "")
        password = validated_data.pop("password")

        user = User.objects.create_user(password=password, role=User.Role.EMPLOYEE, **validated_data)
        EmployeeProfile.objects.create(user=user, department=department, designation=designation, location=location)
        return user


class ProfileUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    phone = serializers.CharField(required=False, allow_blank=True)
    employee_code = serializers.CharField(required=False, allow_blank=True)
    department = serializers.PrimaryKeyRelatedField(queryset=Department.objects.all(), required=False, allow_null=True)
    designation = serializers.PrimaryKeyRelatedField(queryset=Designation.objects.all(), required=False, allow_null=True)
    location = serializers.CharField(required=False, allow_blank=True)
    years_of_experience = serializers.IntegerField(required=False, min_value=0, max_value=60)
    date_of_joining = serializers.DateField(required=False, allow_null=True)
    bio = serializers.CharField(required=False, allow_blank=True)


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(), required=False, allow_null=True, write_only=True
    )
    designation = serializers.PrimaryKeyRelatedField(
        queryset=Designation.objects.all(), required=False, allow_null=True, write_only=True
    )

    class Meta:
        model = User
        fields = ["role", "is_active", "first_name", "last_name", "employee_code", "department", "designation"]

    def update(self, instance, validated_data):
        department = validated_data.pop("department", None) if "department" in validated_data else ...
        designation = validated_data.pop("designation", None) if "designation" in validated_data else ...
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        profile, _ = EmployeeProfile.objects.get_or_create(user=instance)
        if department is not ...:
            profile.department = department
        if designation is not ...:
            profile.designation = designation
        profile.save()
        return instance
