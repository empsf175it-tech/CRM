from django.conf import settings
from django.db import models
from apps.core.models import TenantModel


class Contact(TenantModel):
    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contacts",
        db_index=True,
    )
    first_name = models.CharField(max_length=100, db_index=True)
    last_name = models.CharField(max_length=100, blank=True, default="", db_index=True)
    email = models.EmailField(blank=True, default="", db_index=True)
    secondary_email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    mobile = models.CharField(max_length=40, blank=True, default="")
    job_title = models.CharField(max_length=120, blank=True, default="")
    department_name = models.CharField(max_length=100, blank=True, default="")
    linkedin_url = models.URLField(blank=True, default="")
    is_primary = models.BooleanField(default=False)
    is_decision_maker = models.BooleanField(default=False)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_contacts",
    )
    reports_to = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="direct_reports"
    )
    tags = models.JSONField(default=list, blank=True)
    notes = models.TextField(blank=True, default="")
    custom_data = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-is_primary", "first_name", "last_name"]
        indexes = [
            models.Index(fields=["company", "customer"]),
            models.Index(fields=["company", "email"]),
        ]

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def __str__(self):
        return f"{self.full_name} ({self.email or self.phone})"
