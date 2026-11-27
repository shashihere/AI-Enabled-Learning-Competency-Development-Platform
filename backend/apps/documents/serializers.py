from rest_framework import serializers

from apps.documents.models import DocumentChunk, DocumentTopic, LearningDocument


class DocumentTopicSerializer(serializers.ModelSerializer):
    suggested_competency_name = serializers.CharField(
        source="suggested_competency.name", read_only=True
    )

    class Meta:
        model = DocumentTopic
        fields = [
            "id",
            "title",
            "summary",
            "keywords",
            "suggested_competency",
            "suggested_competency_name",
            "page_range",
        ]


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
        read_only_fields = [
            "uploaded_by",
            "file_type",
            "file_size",
            "page_count",
            "processing_status",
            "processing_message",
        ]
