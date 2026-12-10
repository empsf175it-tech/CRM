from decimal import Decimal
from django.conf import settings
from django.db import models
from apps.core.models import TenantModel


class LeadSource(TenantModel):
    name = models.CharField(max_length=100)
    code = models.SlugField(max_length=100)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"],
                condition=models.Q(is_deleted=False),
                name="unique_lead_source_per_company",
            )
        ]

    def __str__(self):
        return self.name


class Lead(TenantModel):
    STATUS_CHOICES = [
        ("new", "New"),
        ("contacted", "Contacted"),
        ("qualified", "Qualified"),
        ("proposal", "Proposal Sent"),
        ("negotiation", "Negotiation"),
        ("converted", "Converted"),
        ("unqualified", "Unqualified"),
        ("lost", "Lost"),
    ]
    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]
    SOURCE_CHOICES = [
        ("website", "Website"),
        ("referral", "Referral"),
        ("linkedin", "LinkedIn"),
        ("cold_call", "Cold Call"),
        ("email_campaign", "Email Campaign"),
        ("trade_show", "Trade Show"),
        ("partner", "Partner"),
        ("web_form", "Web Form"),
        ("other", "Other"),
    ]

    first_name = models.CharField(max_length=100, db_index=True)
    last_name = models.CharField(max_length=100, blank=True, default="", db_index=True)
    email = models.EmailField(blank=True, default="", db_index=True)
    phone = models.CharField(max_length=40, blank=True, default="", db_index=True)
    company_name = models.CharField(max_length=200, blank=True, default="", db_index=True)
    job_title = models.CharField(max_length=120, blank=True, default="")
    website = models.URLField(blank=True, default="")
    industry = models.CharField(max_length=120, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=100, blank=True, default="")

    source = models.CharField(max_length=40, choices=SOURCE_CHOICES, default="website", db_index=True)
    source_ref = models.ForeignKey(
        LeadSource, on_delete=models.SET_NULL, null=True, blank=True, related_name="leads"
    )
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="new", db_index=True)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default="medium", db_index=True)

    score = models.IntegerField(default=0, db_index=True)
    estimated_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_leads",
        db_index=True,
    )

    next_follow_up = models.DateTimeField(null=True, blank=True, db_index=True)
    first_contacted_at = models.DateTimeField(null=True, blank=True)
    response_time_minutes = models.IntegerField(null=True, blank=True)
    last_activity_at = models.DateTimeField(null=True, blank=True, db_index=True)
    is_inactive = models.BooleanField(default=False, db_index=True)

    converted_at = models.DateTimeField(null=True, blank=True)
    converted_customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="origin_leads",
    )
    converted_deal = models.ForeignKey(
        "deals.Deal",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="origin_leads",
    )

    tags = models.JSONField(default=list, blank=True)
    notes = models.TextField(blank=True, default="")
    custom_data = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "assigned_to", "status"]),
            models.Index(fields=["company", "email"]),
            models.Index(fields=["company", "-score"]),
        ]

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def calculate_score(self) -> int:
        pts = 10
        if self.email:
            pts += 12
        if self.phone:
            pts += 10
        if self.company_name:
            pts += 12
        if self.job_title:
            title_l = self.job_title.lower()
            if any(k in title_l for k in ("ceo", "cto", "cfo", "vp", "director", "head", "founder", "chief")):
                pts += 18
            else:
                pts += 8
        source_weights = {
            "referral": 18,
            "partner": 15,
            "website": 12,
            "web_form": 14,
            "linkedin": 11,
            "trade_show": 10,
            "email_campaign": 9,
            "cold_call": 6,
            "other": 5,
        }
        pts += source_weights.get(self.source, 5)
        if self.estimated_value >= Decimal("50000"):
            pts += 15
        elif self.estimated_value >= Decimal("10000"):
            pts += 10
        elif self.estimated_value > 0:
            pts += 5
        priority_bonus = {"urgent": 10, "high": 7, "medium": 3, "low": 0}
        pts += priority_bonus.get(self.priority, 0)
        return min(100, pts)

    def __str__(self):
        return f"{self.full_name} ({self.company_name or self.email})"


class LeadNote(TenantModel):
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="note_entries")
    content = models.TextField()
    is_pinned = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_pinned", "-created_at"]


class LeadAssignmentRule(TenantModel):
    STRATEGY_CHOICES = [
        ("round_robin", "Round Robin"),
        ("least_loaded", "Least Loaded"),
        ("source_based", "Source Based"),
    ]
    name = models.CharField(max_length=140)
    strategy = models.CharField(max_length=30, choices=STRATEGY_CHOICES, default="round_robin")
    source_filter = models.CharField(max_length=40, blank=True, default="")
    assignees = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="lead_assignment_rules"
    )
    last_assigned_index = models.IntegerField(default=-1)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
