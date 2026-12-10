from decimal import Decimal
from django.db import models
from django.utils.text import slugify
from apps.core.models import TenantModel


class CampaignAudience(TenantModel):
    TARGET_TYPES = [
        ("leads", "Leads"),
        ("customers", "Customers"),
        ("contacts", "Contacts"),
        ("mixed", "Leads & Customers"),
    ]
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True, default="")
    target_type = models.CharField(max_length=20, choices=TARGET_TYPES, default="leads")
    filter_criteria = models.JSONField(default=dict, blank=True)
    estimated_size = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def compute_recipients(self):
        from apps.contacts.models import Contact
        from apps.customers.models import Customer
        from apps.leads.models import Lead

        criteria = self.filter_criteria or {}
        emails = set()
        if self.target_type in ("leads", "mixed"):
            lqs = Lead.objects.filter(company=self.company).exclude(email="")
            if criteria.get("status"):
                lqs = lqs.filter(status=criteria["status"])
            if criteria.get("source"):
                lqs = lqs.filter(source=criteria["source"])
            if criteria.get("min_score"):
                lqs = lqs.filter(score__gte=int(criteria["min_score"]))
            emails.update(lqs.values_list("email", flat=True))
        if self.target_type in ("customers", "mixed"):
            cqs = Customer.objects.filter(company=self.company).exclude(email="")
            if criteria.get("status"):
                cqs = cqs.filter(status=criteria["status"])
            if criteria.get("industry"):
                cqs = cqs.filter(industry__icontains=criteria["industry"])
            emails.update(cqs.values_list("email", flat=True))
        if self.target_type == "contacts":
            ctqs = Contact.objects.filter(company=self.company).exclude(email="")
            emails.update(ctqs.values_list("email", flat=True))
        return sorted(emails)

    def __str__(self):
        return self.name


class MarketingCampaign(TenantModel):
    CHANNEL_CHOICES = [
        ("email", "Email Campaign"),
        ("newsletter", "Newsletter"),
        ("drip_sequence", "Automated Drip Sequence"),
        ("webinar", "Webinar"),
        ("social", "Social Media"),
        ("paid_ads", "Paid Ads"),
        ("event", "Event"),
    ]
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("scheduled", "Scheduled"),
        ("active", "Active"),
        ("paused", "Paused"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    name = models.CharField(max_length=200, db_index=True)
    channel = models.CharField(max_length=24, choices=CHANNEL_CHOICES, default="email")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft", db_index=True)
    audience = models.ForeignKey(
        CampaignAudience, on_delete=models.SET_NULL, null=True, blank=True, related_name="campaigns"
    )
    subject_line = models.CharField(max_length=255, blank=True, default="")
    content_html = models.TextField(blank=True, default="")
    scheduled_at = models.DateTimeField(null=True, blank=True)
    launched_at = models.DateTimeField(null=True, blank=True)
    budget = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    spent = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    revenue_generated = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))

    sent_count = models.PositiveIntegerField(default=0)
    delivered_count = models.PositiveIntegerField(default=0)
    open_count = models.PositiveIntegerField(default=0)
    click_count = models.PositiveIntegerField(default=0)
    conversion_count = models.PositiveIntegerField(default=0)
    unsubscribe_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    @property
    def open_rate(self) -> float:
        return round((self.open_count / self.sent_count) * 100, 1) if self.sent_count else 0.0

    @property
    def click_rate(self) -> float:
        return round((self.click_count / self.sent_count) * 100, 1) if self.sent_count else 0.0

    @property
    def roi_percent(self) -> float:
        cost = self.spent if self.spent > 0 else self.budget
        if not cost or cost <= 0:
            return 0.0
        return round(float((self.revenue_generated - cost) / cost * 100), 1)

    def __str__(self):
        return self.name


class EmailSequence(TenantModel):
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True, default="")
    trigger_event = models.CharField(max_length=60, default="lead_created")
    steps = models.JSONField(
        default=list,
        blank=True,
        help_text="Ordered list of {delay_days, subject, body}",
    )
    enrolled_count = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]


class LandingPage(TenantModel):
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220)
    headline = models.CharField(max_length=255, blank=True, default="")
    subheadline = models.TextField(blank=True, default="")
    body_html = models.TextField(blank=True, default="")
    cta_text = models.CharField(max_length=80, default="Get Started")
    campaign = models.ForeignKey(
        MarketingCampaign, on_delete=models.SET_NULL, null=True, blank=True, related_name="landing_pages"
    )
    is_published = models.BooleanField(default=False)
    views_count = models.PositiveIntegerField(default=0)
    submissions_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:200] or "landing-page"
        super().save(*args, **kwargs)


class WebForm(TenantModel):
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True)
    description = models.TextField(blank=True, default="")
    fields_schema = models.JSONField(
        default=list,
        help_text="List of {name, label, type, required}",
    )
    success_message = models.CharField(
        max_length=255, default="Thank you! Our team will reach out shortly."
    )
    default_lead_source = models.CharField(max_length=40, default="web_form")
    is_active = models.BooleanField(default=True)
    submissions_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "form"
            slug = base
            i = 1
            while WebForm.all_objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{i}"
                i += 1
            self.slug = slug
        super().save(*args, **kwargs)


class WebFormSubmission(TenantModel):
    form = models.ForeignKey(WebForm, on_delete=models.CASCADE, related_name="submissions")
    payload = models.JSONField(default=dict)
    created_lead = models.ForeignKey(
        "leads.Lead", on_delete=models.SET_NULL, null=True, blank=True, related_name="form_submissions"
    )
    source_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
