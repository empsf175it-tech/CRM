from decimal import Decimal
from django.conf import settings
from django.db import models
from apps.core.models import TenantModel


class Pipeline(TenantModel):
    name = models.CharField(max_length=140)
    description = models.TextField(blank=True, default="")
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-is_default", "name"]

    def __str__(self):
        return f"{self.name} ({self.company.name})"


class PipelineStage(TenantModel):
    pipeline = models.ForeignKey(Pipeline, on_delete=models.CASCADE, related_name="stages")
    name = models.CharField(max_length=100)
    order = models.PositiveIntegerField(default=0, db_index=True)
    probability = models.PositiveSmallIntegerField(default=10)
    color = models.CharField(max_length=24, default="#6366f1")
    is_won = models.BooleanField(default=False)
    is_lost = models.BooleanField(default=False)

    class Meta:
        ordering = ["order", "created_at"]

    def __str__(self):
        return f"{self.pipeline.name} / {self.name}"


class Deal(TenantModel):
    STATUS_CHOICES = [
        ("open", "Open"),
        ("won", "Won"),
        ("lost", "Lost"),
    ]
    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("critical", "Critical"),
    ]

    title = models.CharField(max_length=220, db_index=True)
    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deals",
        db_index=True,
    )
    contact = models.ForeignKey(
        "contacts.Contact",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deals",
    )
    pipeline = models.ForeignKey(
        Pipeline, on_delete=models.SET_NULL, null=True, blank=True, related_name="deals"
    )
    stage = models.ForeignKey(
        PipelineStage, on_delete=models.SET_NULL, null=True, blank=True, related_name="deals", db_index=True
    )
    value = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0.00"), db_index=True)
    currency = models.CharField(max_length=10, default="USD")
    probability = models.PositiveSmallIntegerField(default=20)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="open", db_index=True)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default="medium")
    expected_close_date = models.DateField(null=True, blank=True, db_index=True)
    actual_close_date = models.DateField(null=True, blank=True)
    loss_reason = models.CharField(max_length=255, blank=True, default="")
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_deals",
        db_index=True,
    )
    tags = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True, default="")
    custom_data = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "pipeline", "stage"]),
            models.Index(fields=["company", "expected_close_date"]),
        ]

    @property
    def weighted_value(self) -> Decimal:
        return (self.value * Decimal(self.probability) / Decimal("100")).quantize(Decimal("0.01"))

    def __str__(self):
        return f"{self.title} (${self.value})"


class DealStageHistory(TenantModel):
    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="stage_history")
    from_stage = models.ForeignKey(
        PipelineStage, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    to_stage = models.ForeignKey(
        PipelineStage, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
