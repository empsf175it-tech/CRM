from django.conf import settings
from django.db import models
from apps.core.models import TenantModel


class AIInteractionLog(TenantModel):
    FEATURE_CHOICES = [
        ("chat", "Conversational Assistant"),
        ("lead_scoring", "AI Lead Scoring"),
        ("sales_forecast", "AI Sales Forecast"),
        ("churn_prediction", "AI Churn Prediction"),
        ("email_draft", "AI Email Writer"),
        ("sentiment", "Customer Sentiment Analysis"),
        ("customer_summary", "Customer History Summary"),
        ("nl_report", "Natural Language Report"),
        ("recommendations", "Smart Recommendations"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ai_interactions"
    )
    feature = models.CharField(max_length=32, choices=FEATURE_CHOICES, default="chat", db_index=True)
    prompt = models.TextField()
    provider = models.CharField(max_length=40, default="none")
    model_name = models.CharField(max_length=100, blank=True, default="")
    ai_configured = models.BooleanField(default=False)
    response_text = models.TextField(blank=True, default="")
    verified_data_snapshot = models.JSONField(default=dict, blank=True)
    latency_ms = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=32, default="unconfigured")
    error_message = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "user", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.feature} by {self.user.email} ({self.status})"
