from rest_framework import serializers

from apps.assessments.models import (
    Assessment,
    AssessmentAttempt,
    AttemptAnswer,
    DocumentChunk,
    DocumentTopic,
    LearningDocument,
    Question,
    QuestionBank,
    QuestionOption,
)


class DocumentTopicSerializer(serializers.ModelSerializer):
    suggested_competency_name = serializers.CharField(source="suggested_competency.name", read_only=True)

    class Meta:
        model = DocumentTopic
        fields = ["id", "title", "summary", "keywords", "suggested_competency", "suggested_competency_name", "page_range"]


class DocumentChunkSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentChunk
        fields = ["id", "chunk_index", "page_number", "content", "token_count"]


class LearningDocumentSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(source="uploaded_by.username", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    chunk_count = serializers.IntegerField(source="chunks.count", read_only=True)
    topics = DocumentTopicSerializer(many=True, read_only=True)

    class Meta:
        model = LearningDocument
        fields = [
            "id",
            "title",
            "description",
            "uploaded_by",
            "uploaded_by_name",
            "department",
            "department_name",
            "file",
            "file_type",
            "file_size",
            "page_count",
            "processing_status",
            "processing_message",
            "chunk_count",
            "topics",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["uploaded_by", "file_type", "file_size", "page_count", "processing_status", "processing_message"]


class QuestionOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuestionOption
        fields = ["id", "option_key", "option_text", "is_correct"]


class QuestionOptionStudentSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuestionOption
        fields = ["id", "option_key", "option_text"]


class QuestionSerializer(serializers.ModelSerializer):
    options = QuestionOptionSerializer(many=True, required=False)
    competency_name = serializers.CharField(source="competency.name", read_only=True)
    document_title = serializers.CharField(source="document.title", read_only=True)

    class Meta:
        model = Question
        fields = [
            "id",
            "question_bank",
            "competency",
            "competency_name",
            "document",
            "document_title",
            "question_type",
            "question_text",
            "difficulty",
            "correct_answer",
            "explanation",
            "source_page",
            "topic",
            "created_by_ai",
            "approval_status",
            "version",
            "options",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by_ai", "version", "created_at", "updated_at"]

    def create(self, validated_data):
        options_data = validated_data.pop("options", [])
        question = Question.objects.create(**validated_data)
        for opt in options_data:
            QuestionOption.objects.create(
                question=question,
                option_key=opt["option_key"],
                option_text=opt["option_text"],
                is_correct=(opt["option_key"] == question.correct_answer),
            )
        return question

    def update(self, instance, validated_data):
        options_data = validated_data.pop("options", None)
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.version += 1
        instance.save()
        if options_data is not None:
            instance.options.all().delete()
            for opt in options_data:
                QuestionOption.objects.create(
                    question=instance,
                    option_key=opt["option_key"],
                    option_text=opt["option_text"],
                    is_correct=(opt["option_key"] == instance.correct_answer),
                )
        return instance


class QuestionStudentSerializer(serializers.ModelSerializer):
    options = QuestionOptionStudentSerializer(many=True, read_only=True)
    competency_name = serializers.CharField(source="competency.name", read_only=True)

    class Meta:
        model = Question
        fields = ["id", "competency", "competency_name", "question_type", "question_text", "difficulty", "topic", "options"]


class QuestionBankSerializer(serializers.ModelSerializer):
    competency_name = serializers.CharField(source="competency.name", read_only=True)
    question_count = serializers.IntegerField(source="questions.count", read_only=True)
    approved_count = serializers.SerializerMethodField()

    class Meta:
        model = QuestionBank
        fields = ["id", "name", "description", "competency", "competency_name", "department", "is_active", "question_count", "approved_count", "created_at"]

    def get_approved_count(self, obj):
        return obj.questions.filter(approval_status=Question.ApprovalStatus.APPROVED).count()


class AssessmentSerializer(serializers.ModelSerializer):
    designation_title = serializers.CharField(source="designation.title", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    question_count = serializers.IntegerField(source="assessment_questions.count", read_only=True)
    question_ids = serializers.ListField(child=serializers.IntegerField(), write_only=True, required=False)

    class Meta:
        model = Assessment
        fields = [
            "id",
            "title",
            "description",
            "assessment_type",
            "designation",
            "designation_title",
            "department",
            "department_name",
            "time_limit_minutes",
            "passing_score",
            "negative_marking",
            "shuffle_questions",
            "show_results_immediately",
            "updates_competency",
            "is_published",
            "due_date",
            "assigned_to",
            "question_count",
            "question_ids",
            "created_at",
        ]

    def create(self, validated_data):
        question_ids = validated_data.pop("question_ids", [])
        assigned = validated_data.pop("assigned_to", [])
        assessment = Assessment.objects.create(**validated_data)
        if assigned:
            assessment.assigned_to.set(assigned)
        from apps.assessments.models import AssessmentQuestion

        for idx, q in enumerate(Question.objects.filter(id__in=question_ids, approval_status=Question.ApprovalStatus.APPROVED), start=1):
            AssessmentQuestion.objects.create(assessment=assessment, question=q, order=idx, marks=1.0)
        return assessment


class AttemptAnswerResultSerializer(serializers.ModelSerializer):
    question_text = serializers.CharField(source="question.question_text", read_only=True)
    question_type = serializers.CharField(source="question.question_type", read_only=True)
    correct_answer = serializers.CharField(source="question.correct_answer", read_only=True)
    explanation = serializers.CharField(source="question.explanation", read_only=True)
    source_page = serializers.IntegerField(source="question.source_page", read_only=True)
    competency_name = serializers.CharField(source="question.competency.name", read_only=True)
    options = QuestionOptionSerializer(source="question.options", many=True, read_only=True)

    class Meta:
        model = AttemptAnswer
        fields = [
            "id",
            "question",
            "question_text",
            "question_type",
            "options",
            "selected_answer",
            "correct_answer",
            "is_correct",
            "marks_awarded",
            "explanation",
            "source_page",
            "competency_name",
        ]


class AssessmentAttemptSerializer(serializers.ModelSerializer):
    assessment_title = serializers.CharField(source="assessment.title", read_only=True)
    assessment_type = serializers.CharField(source="assessment.assessment_type", read_only=True)
    passing_score = serializers.FloatField(source="assessment.passing_score", read_only=True)
    answers = AttemptAnswerResultSerializer(many=True, read_only=True)

    class Meta:
        model = AssessmentAttempt
        fields = [
            "id",
            "assessment",
            "assessment_title",
            "assessment_type",
            "passing_score",
            "status",
            "started_at",
            "submitted_at",
            "total_marks",
            "marks_obtained",
            "percentage",
            "competency_breakdown",
            "answers",
        ]
