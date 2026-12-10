import uuid
from django.conf import settings
from django.db import models
from apps.core.models import TenantModel


class EmailTemplate(TenantModel):
    CATEGORY_CHOICES = [
        ("sales", "Sales Follow-up"),
        ("onboarding", "Customer Onboarding"),
        ("support", "Customer Support"),
        ("marketing", "Marketing"),
        ("billing", "Billing & Invoice"),
        ("general", "General"),
    ]
    name = models.CharField(max_length=160)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default="general")
    subject = models.CharField(max_length=255)
    body_html = models.TextField()
    body_text = models.TextField(blank=True, default="")
    variables = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class EmailLog(TenantModel):
    STATUS_CHOICES = [
        ("queued", "Queued"),
        ("sent", "Sent"),
        ("delivered", "Delivered"),
        ("opened", "Opened"),
        ("bounced", "Bounced"),
        ("failed", "Failed"),
    ]
    template = models.ForeignKey(EmailTemplate, on_delete=models.SET_NULL, null=True, blank=True)
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="sent_emails"
    )
    to_email = models.EmailField(db_index=True)
    cc_emails = models.JSONField(default=list, blank=True)
    subject = models.CharField(max_length=255)
    body = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="sent", db_index=True)
    error_message = models.TextField(blank=True, default="")
    tracking_token = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True)
    open_count = models.PositiveIntegerField(default=0)
    click_count = models.PositiveIntegerField(default=0)
    opened_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(auto_now_add=True)

    lead = models.ForeignKey("leads.Lead", on_delete=models.SET_NULL, null=True, blank=True, related_name="email_logs")
    customer = models.ForeignKey("customers.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="email_logs")
    contact = models.ForeignKey("contacts.Contact", on_delete=models.SET_NULL, null=True, blank=True, related_name="email_logs")
    deal = models.ForeignKey("deals.Deal", on_delete=models.SET_NULL, null=True, blank=True, related_name="email_logs")

    class Meta:
        ordering = ["-sent_at"]


class CommunicationLog(TenantModel):
    CHANNEL_CHOICES = [
        ("email", "Email"),
        ("call", "Phone Call"),
        ("sms", "SMS"),
        ("whatsapp", "WhatsApp"),
        ("meeting_note", "Meeting Note"),
        ("chat", "Internal Chat"),
    ]
    DIRECTION_CHOICES = [
        ("outbound", "Outbound"),
        ("inbound", "Inbound"),
        ("internal", "Internal"),
    ]

    channel = models.CharField(max_length=24, choices=CHANNEL_CHOICES, default="call", db_index=True)
    direction = models.CharField(max_length=16, choices=DIRECTION_CHOICES, default="outbound")
    subject = models.CharField(max_length=255, blank=True, default="")
    content = models.TextField()
    recipient_address = models.CharField(max_length=200, blank=True, default="")
    duration_seconds = models.PositiveIntegerField(default=0)
    call_outcome = models.CharField(max_length=80, blank=True, default="")
    provider_status = models.CharField(max_length=60, blank=True, default="logged")
    external_id = models.CharField(max_length=160, blank=True, default="")

    lead = models.ForeignKey("leads.Lead", on_delete=models.SET_NULL, null=True, blank=True, related_name="communication_logs")
    customer = models.ForeignKey("customers.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="communication_logs")
    contact = models.ForeignKey("contacts.Contact", on_delete=models.SET_NULL, null=True, blank=True, related_name="communication_logs")
    deal = models.ForeignKey("deals.Deal", on_delete=models.SET_NULL, null=True, blank=True, related_name="communication_logs")

    class Meta:
        ordering = ["-created_at"]


class ChatRoom(TenantModel):
    name = models.CharField(max_length=140)
    description = models.CharField(max_length=255, blank=True, default="")
    is_direct = models.BooleanField(default=False)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="chat_rooms")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ChatMessage(TenantModel):
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="chat_messages"
    )
    content = models.TextField()

    class Meta:
        ordering = ["created_at"]
