from rest_framework import serializers

from apps.learning.models import (
    Course,
    CourseCompetency,
    CourseEnrollment,
    IGOTCourse,
    LearningPath,
    LearningPathItem,
)


class CourseCompetencySerializer(serializers.ModelSerializer):
    competency_name = serializers.CharField(source="competency.name", read_only=True)

    class Meta:
        model = CourseCompetency
        fields = ["id", "competency", "competency_name", "target_level", "relevance_weight"]


class CourseSerializer(serializers.ModelSerializer):
    competencies = CourseCompetencySerializer(source="course_competencies", many=True, read_only=True)
    competency_ids = serializers.ListField(
        child=serializers.IntegerField(), write_only=True, required=False
    )

    class Meta:
        model = Course
        fields = [
            "id",
            "title",
            "description",
            "provider",
            "course_url",
            "duration_hours",
            "difficulty",
            "language",
            "is_active",
            "competencies",
            "competency_ids",
            "created_at",
        ]

    def create(self, validated_data):
        comp_ids = validated_data.pop("competency_ids", [])
        course = Course.objects.create(**validated_data)
        for cid in comp_ids:
            CourseCompetency.objects.get_or_create(course=course, competency_id=cid)
        return course

    def update(self, instance, validated_data):
        comp_ids = validated_data.pop("competency_ids", None)
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save()
        if comp_ids is not None:
            instance.course_competencies.all().delete()
            for cid in comp_ids:
                CourseCompetency.objects.get_or_create(course=instance, competency_id=cid)
        return instance


class IGOTCourseSerializer(serializers.ModelSerializer):
    competency_names = serializers.SerializerMethodField()

    class Meta:
        model = IGOTCourse
        fields = [
            "id",
            "course_id",
            "title",
            "description",
            "provider",
            "course_url",
            "duration_hours",
            "language",
            "difficulty",
            "competency_tags",
            "competencies",
            "competency_names",
            "is_sample_catalog",
            "created_at",
        ]

    def get_competency_names(self, obj):
        return [c.name for c in obj.competencies.all()]


class LearningPathItemSerializer(serializers.ModelSerializer):
    course_title = serializers.SerializerMethodField()
    provider = serializers.SerializerMethodField()
    duration_hours = serializers.SerializerMethodField()
    difficulty = serializers.SerializerMethodField()
    course_url = serializers.SerializerMethodField()
    competency_name = serializers.CharField(source="competency.name", read_only=True)
    verified_by_name = serializers.CharField(source="verified_by.username", read_only=True)

    class Meta:
        model = LearningPathItem
        fields = [
            "id",
            "course",
            "igot_course",
            "course_title",
            "provider",
            "duration_hours",
            "difficulty",
            "course_url",
            "competency",
            "competency_name",
            "priority_order",
            "recommendation_score",
            "is_completed",
            "completion_status",
            "certificate_file",
            "certificate_id",
            "extracted_certificate_text",
            "verification_notes",
            "verification_source",
            "submitted_at",
            "verified_by_name",
            "verified_at",
            "completed_at",
        ]

    def get_course_title(self, obj):
        if obj.course:
            return obj.course.title
        if obj.igot_course:
            return obj.igot_course.title
        return ""

    def get_provider(self, obj):
        if obj.course:
            return obj.course.provider
        if obj.igot_course:
            return obj.igot_course.provider
        return ""

    def get_duration_hours(self, obj):
        if obj.course:
            return obj.course.duration_hours
        if obj.igot_course:
            return obj.igot_course.duration_hours
        return 0

    def get_difficulty(self, obj):
        if obj.course:
            return obj.course.difficulty
        if obj.igot_course:
            return obj.igot_course.difficulty
        return "intermediate"

    def get_course_url(self, obj):
        if obj.course:
            return obj.course.course_url
        if obj.igot_course:
            return obj.igot_course.course_url
        return ""


class LearningPathVerificationSerializer(LearningPathItemSerializer):
    employee_id = serializers.IntegerField(source="learning_path.employee.id", read_only=True)
    employee_username = serializers.CharField(source="learning_path.employee.username", read_only=True)
    employee_name = serializers.SerializerMethodField()
    path_title = serializers.CharField(source="learning_path.title", read_only=True)

    class Meta(LearningPathItemSerializer.Meta):
        fields = LearningPathItemSerializer.Meta.fields + [
            "employee_id",
            "employee_username",
            "employee_name",
            "path_title",
        ]

    def get_employee_name(self, obj):
        u = obj.learning_path.employee
        full = f"{u.first_name} {u.last_name}".strip()
        return full or u.username


class LearningPathSerializer(serializers.ModelSerializer):
    items = LearningPathItemSerializer(many=True, read_only=True)

    class Meta:
        model = LearningPath
        fields = ["id", "title", "description", "status", "items", "created_at", "updated_at"]


class CourseEnrollmentSerializer(serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    provider = serializers.SerializerMethodField()
    duration_hours = serializers.SerializerMethodField()
    course_url = serializers.SerializerMethodField()

    class Meta:
        model = CourseEnrollment
        fields = [
            "id",
            "course",
            "igot_course",
            "title",
            "provider",
            "duration_hours",
            "course_url",
            "status",
            "progress_percent",
            "certificate_file",
            "certificate_id",
            "verification_status",
            "sync_source",
            "enrolled_at",
            "completed_at",
        ]

    def get_title(self, obj):
        return obj.course.title if obj.course else (obj.igot_course.title if obj.igot_course else "")

    def get_provider(self, obj):
        return obj.course.provider if obj.course else (obj.igot_course.provider if obj.igot_course else "")

    def get_duration_hours(self, obj):
        return obj.course.duration_hours if obj.course else (obj.igot_course.duration_hours if obj.igot_course else 0)

    def get_course_url(self, obj):
        return obj.course.course_url if obj.course else (obj.igot_course.course_url if obj.igot_course else "")
