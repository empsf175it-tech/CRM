from rest_framework import serializers
from apps.deals.models import Deal, DealStageHistory, Pipeline, PipelineStage


class PipelineStageSerializer(serializers.ModelSerializer):
    deal_count = serializers.SerializerMethodField()
    total_value = serializers.SerializerMethodField()

    class Meta:
        model = PipelineStage
        fields = [
            "id", "pipeline", "name", "order", "probability", "color",
            "is_won", "is_lost", "deal_count", "total_value", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_deal_count(self, obj):
        return obj.deals.filter(is_deleted=False).count()

    def get_total_value(self, obj):
        from django.db.models import Sum

        val = obj.deals.filter(is_deleted=False).aggregate(s=Sum("value"))["s"] or 0
        return float(val)


class PipelineSerializer(serializers.ModelSerializer):
    stages = PipelineStageSerializer(many=True, read_only=True)

    class Meta:
        model = Pipeline
        fields = [
            "id", "name", "description", "is_default", "is_active",
            "stages", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class DealStageHistorySerializer(serializers.ModelSerializer):
    from_stage_name = serializers.CharField(source="from_stage.name", read_only=True, default="")
    to_stage_name = serializers.CharField(source="to_stage.name", read_only=True, default="")
    changed_by_name = serializers.CharField(source="changed_by.full_name", read_only=True, default="")

    class Meta:
        model = DealStageHistory
        fields = [
            "id", "deal", "from_stage", "from_stage_name", "to_stage",
            "to_stage_name", "changed_by", "changed_by_name", "notes", "created_at",
        ]


class DealSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")
    contact_name = serializers.CharField(source="contact.full_name", read_only=True, default="")
    pipeline_name = serializers.CharField(source="pipeline.name", read_only=True, default="")
    stage_name = serializers.CharField(source="stage.name", read_only=True, default="")
    stage_color = serializers.CharField(source="stage.color", read_only=True, default="#6366f1")
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default="")
    weighted_value = serializers.ReadOnlyField()

    class Meta:
        model = Deal
        fields = [
            "id", "title", "customer", "customer_name", "contact", "contact_name",
            "pipeline", "pipeline_name", "stage", "stage_name", "stage_color",
            "value", "weighted_value", "currency", "probability", "status", "priority",
            "expected_close_date", "actual_close_date", "loss_reason",
            "assigned_to", "assigned_to_name", "branch", "tags", "description",
            "custom_data", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
