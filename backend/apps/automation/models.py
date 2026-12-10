from django.db import models
from apps.core.models import TenantModel


class Automation(TenantModel):
    name = models.CharField(max_length=180, db_index=True)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    # Visual node-based workflow graph (nodes + edges + coordinates + conditions)
    graph_json = models.JSONField(default=dict, blank=True)
    conditions = models.JSONField(
        default=list,
        blank=True,
        help_text="List of {field, operator, value} conditions evaluated before actions.",
    )
    execution_count = models.PositiveIntegerField(default=0)
    last_executed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.name} ({'Active' if self.is_active else 'Paused'})"


class AutomationTrigger(TenantModel):
    TRIGGER_TYPES = [
        ("lead_created", "New Lead Created"),
        ("lead_status_changed", "Lead Status Changed"),
        ("customer_created", "New Customer Created"),
        ("deal_stage_changed", "Deal Stage Changed"),
        ("deal_won", "Deal Won"),
        ("deal_lost", "Deal Lost"),
        ("task_completed", "Task Completed"),
        ("invoice_overdue", "Invoice Overdue"),
        ("payment_received", "Payment Received"),
        ("ticket_created", "Ticket Created"),
    ]

    automation = models.ForeignKey(Automation, on_delete=models.CASCADE, related_name="triggers")
    trigger_type = models.CharField(max_length=40, choices=TRIGGER_TYPES, db_index=True)
    config = models.JSONField(default=dict, blank=True)

    class Meta:
        indexes = [models.Index(fields=["company", "trigger_type"])]

    def __str__(self):
        return f"{self.automation.name}: {self.trigger_type}"


class AutomationAction(TenantModel):
    ACTION_TYPES = [
        ("assign_lead", "Assign Lead"),
        ("create_task", "Create Task"),
        ("send_email", "Send Email"),
        ("send_notification", "Send Notification"),
        ("update_lead_status", "Update Lead Status"),
        ("update_deal_stage", "Update Deal Stage"),
        ("create_follow_up", "Create Follow-Up"),
        ("assign_employee", "Assign Employee"),
    ]

    automation = models.ForeignKey(Automation, on_delete=models.CASCADE, related_name="actions")
    action_type = models.CharField(max_length=40, choices=ACTION_TYPES)
    order = models.PositiveIntegerField(default=1)
    config = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["order", "created_at"]

    def __str__(self):
        return f"{self.automation.name} -> {self.action_type}"


class AutomationExecutionLog(TenantModel):
    STATUS_CHOICES = [
        ("queued", "Queued"),
        ("running", "Running"),
        ("success", "Success"),
        ("failed", "Failed"),
        ("skipped", "Skipped (Conditions Not Met)"),
    ]

    automation = models.ForeignKey(Automation, on_delete=models.CASCADE, related_name="execution_logs")
    trigger_event = models.CharField(max_length=50, db_index=True)
    resource_type = models.CharField(max_length=60)
    resource_id = models.CharField(max_length=100)
    idempotency_key = models.CharField(max_length=180, blank=True, default="", db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued", db_index=True)
    steps_log = models.JSONField(default=list, blank=True)
    error_message = models.TextField(blank=True, default="")
    retry_count = models.PositiveSmallIntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
