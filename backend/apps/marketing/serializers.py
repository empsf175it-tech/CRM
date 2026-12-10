from rest_framework import serializers
from apps.marketing.models import (
    CampaignAudience,
    EmailSequence,
    LandingPage,
    MarketingCampaign,
    WebForm,
    WebFormSubmission,
)


class CampaignAudienceSerializer(serializers.ModelSerializer):
    class Meta:
        model = CampaignAudience
        fields = [
            "id", "name", "description", "target_type", "filter_criteria",
            "estimated_size", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "estimated_size", "created_at", "updated_at"]


class MarketingCampaignSerializer(serializers.ModelSerializer):
    audience_name = serializers.CharField(source="audience.name", read_only=True, default="")
    open_rate = serializers.ReadOnlyField()
    click_rate = serializers.ReadOnlyField()
    roi_percent = serializers.ReadOnlyField()

    class Meta:
        model = MarketingCampaign
        fields = [
            "id", "name", "channel", "status", "audience", "audience_name",
            "subject_line", "content_html", "scheduled_at", "launched_at",
            "budget", "spent", "revenue_generated", "sent_count", "delivered_count",
            "open_count", "click_count", "conversion_count", "unsubscribe_count",
            "open_rate", "click_rate", "roi_percent", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "launched_at", "created_at", "updated_at"]


class EmailSequenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailSequence
        fields = [
            "id", "name", "description", "trigger_event", "steps",
            "enrolled_count", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class LandingPageSerializer(serializers.ModelSerializer):
    campaign_name = serializers.CharField(source="campaign.name", read_only=True, default="")

    class Meta:
        model = LandingPage
        fields = [
            "id", "title", "slug", "headline", "subheadline", "body_html",
            "cta_text", "campaign", "campaign_name", "is_published",
            "views_count", "submissions_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "views_count", "submissions_count", "created_at", "updated_at"]


class WebFormSerializer(serializers.ModelSerializer):
    class Meta:
        model = WebForm
        fields = [
            "id", "name", "slug", "description", "fields_schema",
            "success_message", "default_lead_source", "is_active",
            "submissions_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "slug", "submissions_count", "created_at", "updated_at"]


class WebFormSubmissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = WebFormSubmission
        fields = ["id", "form", "payload", "created_lead", "source_ip", "created_at"]
