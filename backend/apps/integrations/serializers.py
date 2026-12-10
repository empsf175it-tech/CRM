from rest_framework import serializers
from apps.core.models import AuditLog
from apps.integrations.models import (
    APIKey,
    CustomField,
    CustomFieldValue,
    CustomModule,
    CustomModuleRecord,
    IntegrationConfiguration,
)


class IntegrationConfigurationSerializer(serializers.ModelSerializer):
    secrets = serializers.DictField(write_only=True, required=False)
    masked_secrets = serializers.SerializerMethodField()

    class Meta:
        model = IntegrationConfiguration
        fields = [
            "id", "provider", "display_name", "is_active", "config_json",
            "secrets", "masked_secrets", "last_verified_at", "last_status",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "masked_secrets", "last_verified_at", "created_at", "updated_at"]

    def get_masked_secrets(self, obj):
        return obj.get_masked_secrets()

    def create(self, validated_data):
        secrets_data = validated_data.pop("secrets", None)
        instance = IntegrationConfiguration(**validated_data)
        if secrets_data:
            instance.set_secrets(secrets_data)
            instance.last_status = "configured"
        instance.save()
        return instance

    def update(self, instance, validated_data):
        secrets_data = validated_data.pop("secrets", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if secrets_data:
            instance.set_secrets(secrets_data)
            instance.last_status = "configured"
        instance.save()
        return instance


class APIKeySerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source="owner.full_name", read_only=True)

    class Meta:
        model = APIKey
        fields = [
            "id", "name", "prefix", "owner", "owner_name", "scopes",
            "is_active", "expires_at", "last_used_at", "created_at",
        ]
        read_only_fields = ["id", "prefix", "owner", "last_used_at", "created_at"]


class CustomFieldSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomField
        fields = [
            "id", "module", "name", "slug", "field_type", "options",
            "is_required", "is_active", "display_order", "created_at",
        ]
        read_only_fields = ["id", "slug", "created_at"]


class CustomFieldValueSerializer(serializers.ModelSerializer):
    field_name = serializers.CharField(source="custom_field.name", read_only=True)
    field_slug = serializers.CharField(source="custom_field.slug", read_only=True)

    class Meta:
        model = CustomFieldValue
        fields = ["id", "custom_field", "field_name", "field_slug", "record_id", "value_text", "value_json"]


class CustomModuleSerializer(serializers.ModelSerializer):
    records_count = serializers.SerializerMethodField()

    class Meta:
        model = CustomModule
        fields = ["id", "name", "slug", "icon", "description", "schema", "is_active", "records_count", "created_at"]
        read_only_fields = ["id", "slug", "created_at"]

    def get_records_count(self, obj):
        return obj.records.filter(is_deleted=False).count()


class CustomModuleRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomModuleRecord
        fields = ["id", "module", "title", "data", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class AuditLogSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True, default="")
    user_name = serializers.CharField(source="user.full_name", read_only=True, default="System")

    class Meta:
        model = AuditLog
        fields = [
            "id", "user", "user_email", "user_name", "action", "resource_type",
            "resource_id", "resource_name", "changes", "ip_address", "created_at",
        ]
