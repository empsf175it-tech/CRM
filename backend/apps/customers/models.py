from decimal import Decimal
from django.conf import settings
from django.db import models
from apps.core.models import TenantModel


class CustomerCategory(TenantModel):
    name = models.CharField(max_length=100)
    color = models.CharField(max_length=24, default="#6366f1")
    description = models.TextField(blank=True, default="")

    class Meta:
        verbose_name_plural = "Customer Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class CustomerSegment(TenantModel):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    rules = models.JSONField(
        default=dict,
        blank=True,
        help_text="Dynamic filter rules, e.g. {'min_ltv': 10000, 'industry': 'SaaS', 'churn_risk': 'high'}",
    )
    is_dynamic = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Customer(TenantModel):
    TYPE_CHOICES = [
        ("company", "Company"),
        ("individual", "Individual"),
    ]
    STATUS_CHOICES = [
        ("active", "Active"),
        ("onboarding", "Onboarding"),
        ("vip", "VIP"),
        ("at_risk", "At Risk"),
        ("inactive", "Inactive"),
        ("churned", "Churned"),
    ]
    CHURN_RISK_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("critical", "Critical"),
    ]
    JOURNEY_STAGES = [
        ("onboarding", "Onboarding"),
        ("adoption", "Adoption"),
        ("growth", "Growth"),
        ("renewal", "Renewal"),
        ("advocacy", "Advocacy"),
        ("at_risk", "At Risk"),
    ]

    name = models.CharField(max_length=200, db_index=True)
    customer_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default="company", db_index=True)
    email = models.EmailField(blank=True, default="", db_index=True)
    phone = models.CharField(max_length=40, blank=True, default="")
    website = models.URLField(blank=True, default="")
    industry = models.CharField(max_length=120, blank=True, default="", db_index=True)
    company_size = models.CharField(max_length=50, blank=True, default="")
    annual_revenue = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0.00"))
    tax_number = models.CharField(max_length=80, blank=True, default="")

    address = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    state = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=100, blank=True, default="")
    postal_code = models.CharField(max_length=30, blank=True, default="")

    category = models.ForeignKey(
        CustomerCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name="customers"
    )
    segment = models.ForeignKey(
        CustomerSegment, on_delete=models.SET_NULL, null=True, blank=True, related_name="customers"
    )
    parent_customer = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="subsidiaries"
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_customers",
        db_index=True,
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active", db_index=True)
    journey_stage = models.CharField(max_length=24, choices=JOURNEY_STAGES, default="onboarding", db_index=True)
    lifetime_value = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0.00"), db_index=True)
    health_score = models.IntegerField(default=75, db_index=True)
    engagement_score = models.IntegerField(default=65)
    churn_risk = models.CharField(max_length=20, choices=CHURN_RISK_CHOICES, default="low", db_index=True)
    last_interaction_at = models.DateTimeField(null=True, blank=True)

    tags = models.JSONField(default=list, blank=True)
    notes = models.TextField(blank=True, default="")
    custom_data = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "churn_risk"]),
            models.Index(fields=["company", "-lifetime_value"]),
        ]

    def recalculate_health_and_ltv(self):
        from django.db.models import Sum
        from django.utils import timezone
        from datetime import timedelta

        paid_total = (
            self.invoices.filter(is_deleted=False, status="paid").aggregate(s=Sum("total_amount"))["s"]
            or Decimal("0.00")
        )
        won_deals_total = (
            self.deals.filter(is_deleted=False, status="won").aggregate(s=Sum("value"))["s"]
            or Decimal("0.00")
        )
        self.lifetime_value = max(paid_total, won_deals_total)

        score = 65
        if self.lifetime_value >= Decimal("25000"):
            score += 15
        elif self.lifetime_value > 0:
            score += 8

        open_high_tickets = self.tickets.filter(
            is_deleted=False, status__in=["new", "open", "in_progress"], priority__in=["high", "urgent"]
        ).count()
        score -= min(30, open_high_tickets * 12)

        overdue_invoices = self.invoices.filter(is_deleted=False, status="overdue").count()
        score -= min(25, overdue_invoices * 15)

        if self.last_interaction_at:
            days_idle = (timezone.now() - self.last_interaction_at).days
            if days_idle <= 14:
                score += 12
            elif days_idle > 60:
                score -= 20
            elif days_idle > 30:
                score -= 10

        self.health_score = max(0, min(100, score))
        if self.health_score < 35:
            self.churn_risk = "critical"
        elif self.health_score < 55:
            self.churn_risk = "high"
        elif self.health_score < 72:
            self.churn_risk = "medium"
        else:
            self.churn_risk = "low"
        self.save(update_fields=["lifetime_value", "health_score", "churn_risk", "updated_at"])

    def __str__(self):
        return self.name


class CustomerNote(TenantModel):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="note_entries")
    content = models.TextField()
    is_pinned = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_pinned", "-created_at"]


class CustomerRelationship(TenantModel):
    RELATION_TYPES = [
        ("parent", "Parent Company"),
        ("subsidiary", "Subsidiary"),
        ("partner", "Partner"),
        ("referrer", "Referrer"),
        ("vendor", "Vendor"),
        ("affiliate", "Affiliate"),
    ]
    from_customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="outgoing_relationships")
    to_customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="incoming_relationships")
    relationship_type = models.CharField(max_length=30, choices=RELATION_TYPES, default="partner")
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
