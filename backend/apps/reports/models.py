from django.db import models
from apps.core.models import TenantModel


class SavedReport(TenantModel):
    REPORT_TYPES = [
        ("sales", "Sales Report"),
        ("leads", "Lead Report"),
        ("customers", "Customer Report"),
        ("revenue", "Revenue Report"),
        ("employees", "Employee Performance Report"),
        ("deals", "Deal Report"),
        ("marketing", "Marketing Report"),
        ("activities", "Activity Report"),
        ("support", "Support Report"),
        ("invoices", "Invoice Report"),
        ("payments", "Payment Report"),
    ]
    SCHEDULE_CHOICES = [
        ("none", "Manual Only"),
        ("daily", "Daily"),
        ("weekly", "Weekly"),
        ("monthly", "Monthly"),
    ]

    name = models.CharField(max_length=180)
    description = models.TextField(blank=True, default="")
    report_type = models.CharField(max_length=30, choices=REPORT_TYPES, db_index=True)
    config = models.JSONField(
        default=dict,
        blank=True,
        help_text="Filters, date range, group_by, sort_by, columns, chart_type.",
    )
    schedule_frequency = models.CharField(max_length=20, choices=SCHEDULE_CHOICES, default="none")
    is_shared = models.BooleanField(default=False)
    shared_roles = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.name} ({self.report_type})"
