from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.automation.engine import run_automation_log
from apps.automation.models import (
    Automation,
    AutomationAction,
    AutomationExecutionLog,
    AutomationTrigger,
)
from apps.automation.serializers import (
    AutomationExecutionLogSerializer,
    AutomationSerializer,
)
from apps.core.mixins import TenantScopedMixin


class AutomationViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Automation.objects.prefetch_related("triggers", "actions").all()
    serializer_class = AutomationSerializer
    permission_module = "automations"
    filterset_fields = ["is_active"]
    search_fields = ["name", "description"]

    @action(detail=True, methods=["post"])
    def toggle(self, request, pk=None):
        auto = self.get_object()
        auto.is_active = not auto.is_active
        auto.save(update_fields=["is_active", "updated_at"])
        return Response(AutomationSerializer(auto).data)

    @action(detail=False, methods=["get"])
    def metadata(self, request):
        return Response({
            "triggers": [{"value": k, "label": v} for k, v in AutomationTrigger.TRIGGER_TYPES],
            "actions": [{"value": k, "label": v} for k, v in AutomationAction.ACTION_TYPES],
            "condition_fields": [
                {"value": "lead_source", "label": "Lead Source"},
                {"value": "lead_score", "label": "Lead Score"},
                {"value": "deal_value", "label": "Deal Value"},
                {"value": "customer_category", "label": "Customer Category"},
                {"value": "employee_assignment", "label": "Employee Assignment"},
                {"value": "task_status", "label": "Task Status"},
                {"value": "payment_status", "label": "Payment Status"},
            ],
            "operators": [
                {"value": "equals", "label": "Equals"},
                {"value": "not_equals", "label": "Does Not Equal"},
                {"value": "contains", "label": "Contains"},
                {"value": "gte", "label": "Greater Than or Equal"},
                {"value": "gt", "label": "Greater Than"},
                {"value": "lte", "label": "Less Than or Equal"},
                {"value": "lt", "label": "Less Than"},
            ],
        })


class AutomationExecutionLogViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    queryset = AutomationExecutionLog.objects.select_related("automation").all()
    serializer_class = AutomationExecutionLogSerializer
    permission_module = "automations"
    filterset_fields = ["automation", "status", "trigger_event"]

    @action(detail=True, methods=["post"])
    def retry(self, request, pk=None):
        log = self.get_object()
        log.retry_count += 1
        log.status = "queued"
        log.error_message = ""
        log.save(update_fields=["retry_count", "status", "error_message"])
        run_automation_log(str(log.id))
        log.refresh_from_db()
        return Response(AutomationExecutionLogSerializer(log).data)
