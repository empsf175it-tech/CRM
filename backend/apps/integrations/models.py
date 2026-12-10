import hashlib
import json
import secrets
from django.conf import settings
from django.db import models
from django.utils.text import slugify
from apps.core.encryption import decrypt_value, encrypt_value, mask_secret
from apps.core.models import TenantModel


class IntegrationConfiguration(TenantModel):
    PROVIDER_CHOICES = [
        ("smtp", "SMTP Email"),
        ("whatsapp", "WhatsApp Business API"),
        ("twilio_sms", "Twilio SMS"),
        ("stripe", "Stripe Payments"),
        ("razorpay", "Razorpay Payments"),
        ("google_calendar", "Google Calendar OAuth"),
        ("ai_provider", "AI Provider (OpenAI/Gemini/Anthropic/Ollama)"),
        ("slack", "Slack Notifications"),
        ("webhook", "Outbound Webhook"),
    ]

    provider = models.CharField(max_length=40, choices=PROVIDER_CHOICES, db_index=True)
    display_name = models.CharField(max_length=140)
    is_active = models.BooleanField(default=False)
    config_json = models.JSONField(default=dict, blank=True, help_text="Non-sensitive provider configuration.")
    encrypted_secrets = models.TextField(blank=True, default="", help_text="Fernet-encrypted JSON dictionary of secrets.")
    last_verified_at = models.DateTimeField(null=True, blank=True)
    last_status = models.CharField(max_length=40, default="unconfigured")

    class Meta:
        ordering = ["provider"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "provider"],
                condition=models.Q(is_deleted=False),
                name="unique_provider_per_company",
            )
        ]

    def set_secrets(self, secret_dict: dict):
        current = self.get_all_secrets()
        for k, v in (secret_dict or {}).items():
            if v is not None and v != "":
                current[k] = str(v)
        self.encrypted_secrets = encrypt_value(json.dumps(current)) if current else ""

    def get_all_secrets(self) -> dict:
        if not self.encrypted_secrets:
            return {}
        raw = decrypt_value(self.encrypted_secrets)
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}

    def get_secret(self, key: str, default: str = "") -> str:
        return self.get_all_secrets().get(key, default)

    def get_masked_secrets(self) -> dict:
        return {k: mask_secret(v) for k, v in self.get_all_secrets().items()}

    def __str__(self):
        return f"{self.company.name} — {self.provider}"


class APIKey(TenantModel):
    name = models.CharField(max_length=140)
    prefix = models.CharField(max_length=16, db_index=True)
    key_hash = models.CharField(max_length=128, unique=True, db_index=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="api_keys"
    )
    scopes = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @classmethod
    def generate(cls, *, company, owner, name: str, scopes=None, expires_at=None, branch=None):
        raw_key = f"mrd_{secrets.token_urlsafe(32)}"
        prefix = raw_key[:12]
        key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        obj = cls.objects.create(
            company=company,
            branch=branch,
            created_by=owner,
            updated_by=owner,
            owner=owner,
            name=name,
            prefix=prefix,
            key_hash=key_hash,
            scopes=scopes or ["read", "write"],
            expires_at=expires_at,
        )
        return obj, raw_key

    def __str__(self):
        return f"{self.name} ({self.prefix}...)"


class CustomField(TenantModel):
    MODULE_CHOICES = [
        ("lead", "Lead"),
        ("customer", "Customer"),
        ("contact", "Contact"),
        ("deal", "Deal"),
        ("task", "Task"),
        ("ticket", "Support Ticket"),
        ("invoice", "Invoice"),
    ]
    FIELD_TYPES = [
        ("text", "Text"),
        ("number", "Number"),
        ("date", "Date"),
        ("select", "Dropdown Select"),
        ("boolean", "Checkbox"),
        ("email", "Email"),
        ("url", "URL"),
    ]

    module = models.CharField(max_length=30, choices=MODULE_CHOICES, db_index=True)
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100)
    field_type = models.CharField(max_length=20, choices=FIELD_TYPES, default="text")
    options = models.JSONField(default=list, blank=True)
    is_required = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["module", "display_order", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "module", "slug"],
                condition=models.Q(is_deleted=False),
                name="unique_custom_field_per_module",
            )
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name).replace("-", "_")
        super().save(*args, **kwargs)


class CustomFieldValue(TenantModel):
    custom_field = models.ForeignKey(CustomField, on_delete=models.CASCADE, related_name="values")
    record_id = models.CharField(max_length=100, db_index=True)
    value_text = models.TextField(blank=True, default="")
    value_json = models.JSONField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["custom_field", "record_id"],
                condition=models.Q(is_deleted=False),
                name="unique_custom_field_value_per_record",
            )
        ]


class CustomModule(TenantModel):
    """Allows enterprises to build custom CRM objects & tables dynamically."""

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=120)
    icon = models.CharField(max_length=60, default="layers")
    description = models.TextField(blank=True, default="")
    schema = models.JSONField(
        default=list,
        help_text="Field definitions: [{name, label, type, required, options}]",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name).replace("-", "_")
        super().save(*args, **kwargs)


class CustomModuleRecord(TenantModel):
    module = models.ForeignKey(CustomModule, on_delete=models.CASCADE, related_name="records")
    title = models.CharField(max_length=220, db_index=True)
    data = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
