from rest_framework import serializers
from apps.documents.models import Document, DocumentCategory, DocumentVersion


class DocumentCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentCategory
        fields = ["id", "name", "description", "color", "created_at"]
        read_only_fields = ["id", "created_at"]


class DocumentVersionSerializer(serializers.ModelSerializer):
    uploaded_by = serializers.CharField(source="created_by.full_name", read_only=True, default="")

    class Meta:
        model = DocumentVersion
        fields = ["id", "version_number", "file_size", "change_notes", "uploaded_by", "created_at"]


class DocumentSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True, default="")
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")
    deal_title = serializers.CharField(source="deal.title", read_only=True, default="")
    owner_name = serializers.CharField(source="created_by.full_name", read_only=True, default="")
    versions = DocumentVersionSerializer(many=True, read_only=True)

    class Meta:
        model = Document
        fields = [
            "id", "title", "description", "category", "category_name",
            "file", "file_name", "file_size", "mime_type", "version_number",
            "access_level", "shared_with", "customer", "customer_name",
            "deal", "deal_title", "lead", "employee", "tags", "owner_name",
            "versions", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "file_name", "file_size", "mime_type", "version_number", "created_at", "updated_at"]
