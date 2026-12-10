from django.conf import settings
from django.db import models
from apps.core.models import TenantModel


class Notification(TenantModel):
    CATEGORY_CHOICES = [
        ("lead", "Lead"),
        ("customer", "Customer"),
        ("task", "Task"),
        ("meeting", "Meeting"),
        ("deal", "Deal"),
        ("payment", "Payment"),
        ("ticket", "Support Ticket"),
        ("automation", "Automation"),
        ("chat", "Team Chat"),
        ("system", "System"),
    ]
    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("normal", "Normal"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        db_index=True,
    )
    category = models.CharField(max_length=24, choices=CATEGORY_CHOICES, default="system", db_index=True)
    priority = models.CharField(max_length=16, choices=PRIORITY_CHOICES, default="normal")
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=255, blank=True, default="")
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"]),
        ]

    def __str__(self):
        return f"[{self.category}] {self.title} -> {self.recipient.email}"
