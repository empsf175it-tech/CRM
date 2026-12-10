from django.conf import settings
from django.db import models
from django.utils.text import slugify
from apps.core.models import TenantModel
from apps.core.validators import validate_upload_file


class SupportTicket(TenantModel):
    STATUS_CHOICES = [
        ("new", "New"),
        ("open", "Open"),
        ("in_progress", "In Progress"),
        ("waiting", "Waiting for Customer"),
        ("resolved", "Resolved"),
        ("closed", "Closed"),
    ]
    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]
    CATEGORY_CHOICES = [
        ("technical", "Technical Issue"),
        ("billing", "Billing & Invoice"),
        ("onboarding", "Onboarding"),
        ("feature_request", "Feature Request"),
        ("complaint", "Customer Complaint"),
        ("general", "General Inquiry"),
    ]

    ticket_number = models.CharField(max_length=40, db_index=True, blank=True)
    subject = models.CharField(max_length=240, db_index=True)
    description = models.TextField()
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="new", db_index=True)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default="medium", db_index=True)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default="general", db_index=True)

    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets"
    )
    contact = models.ForeignKey(
        "contacts.Contact", on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets"
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tickets",
        db_index=True,
    )

    first_response_at = models.DateTimeField(null=True, blank=True)
    response_time_minutes = models.IntegerField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    sla_due_at = models.DateTimeField(null=True, blank=True)

    satisfaction_rating = models.PositiveSmallIntegerField(null=True, blank=True)
    customer_feedback = models.TextField(blank=True, default="")
    tags = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "status", "priority"]),
            models.Index(fields=["company", "ticket_number"]),
        ]

    def save(self, *args, **kwargs):
        if not self.ticket_number and self.company_id:
            count = SupportTicket.all_objects.filter(company_id=self.company_id).count() + 1
            self.ticket_number = f"TKT-{count:05d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.ticket_number}: {self.subject}"


class TicketComment(TenantModel):
    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="ticket_comments"
    )
    content = models.TextField()
    is_internal = models.BooleanField(default=False)
    attachment = models.FileField(
        upload_to="ticket_attachments/", null=True, blank=True, validators=[validate_upload_file]
    )

    class Meta:
        ordering = ["created_at"]


class KnowledgeBaseArticle(TenantModel):
    title = models.CharField(max_length=240, db_index=True)
    slug = models.SlugField(max_length=255)
    category = models.CharField(max_length=80, default="General", db_index=True)
    summary = models.CharField(max_length=320, blank=True, default="")
    content = models.TextField()
    tags = models.JSONField(default=list, blank=True)
    is_published = models.BooleanField(default=True, db_index=True)
    views_count = models.PositiveIntegerField(default=0)
    helpful_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-updated_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:240] or "article"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title
