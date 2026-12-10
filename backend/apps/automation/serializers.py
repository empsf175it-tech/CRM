from django.db import transaction
from rest_framework import serializers
from apps.automation.models import (
    Automation,
    AutomationAction,
    AutomationExecutionLog,
    AutomationTrigger,
)


class AutomationTriggerSerializer(serializers.ModelSerializer):
    class Meta:
        model = AutomationTrigger
        fields = ["id", "trigger_type", "config"]


class AutomationActionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AutomationAction
        fields = ["id", "action_type", "order", "config"]


class AutomationExecutionLogSerializer(serializers.ModelSerializer):
    automation_name = serializers.CharField(source="automation.name", read_only=True)

    class Meta:
        model = AutomationExecutionLog
        fields = [
            "id", "automation", "automation_name", "trigger_event", "resource_type",
            "resource_id", "status", "steps_log", "error_message", "retry_count",
            "started_at", "completed_at", "created_at",
        ]


class AutomationSerializer(serializers.ModelSerializer):
    triggers = AutomationTriggerSerializer(many=True, required=False)
    actions = AutomationActionSerializer(many=True, required=False)

    class Meta:
        model = Automation
        fields = [
            "id", "name", "description", "is_active", "graph_json", "conditions",
            "execution_count", "last_executed_at", "triggers", "actions",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "execution_count", "last_executed_at", "created_at", "updated_at"]

    @transaction.atomic
    def create(self, validated_data):
        triggers_data = validated_data.pop("triggers", [])
        actions_data = validated_data.pop("actions", [])
        automation = Automation.objects.create(**validated_data)
        self._sync_children(automation, triggers_data, actions_data)
        return automation

    @transaction.atomic
    def update(self, instance, validated_data):
        triggers_data = validated_data.pop("triggers", None)
        actions_data = validated_data.pop("actions", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if triggers_data is not None or actions_data is not None:
            self._sync_children(instance, triggers_data, actions_data)
        return instance

    def _sync_children(self, automation, triggers_data, actions_data):
        if triggers_data is not None:
            automation.triggers.all().delete()
            for t in triggers_data:
                AutomationTrigger.objects.create(
                    company=automation.company,
                    branch=automation.branch,
                    automation=automation,
                    trigger_type=t["trigger_type"],
                    config=t.get("config", {}),
                )
        if actions_data is not None:
            automation.actions.all().delete()
            for idx, a in enumerate(actions_data, start=1):
                AutomationAction.objects.create(
                    company=automation.company,
                    branch=automation.branch,
                    automation=automation,
                    action_type=a["action_type"],
                    order=a.get("order", idx),
                    config=a.get("config", {}),
                )
