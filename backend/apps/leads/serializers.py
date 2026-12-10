from rest_framework import serializers
from apps.leads.models import Lead, LeadAssignmentRule, LeadNote, LeadSource


class LeadSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadSource
        fields = ["id", "name", "code", "description", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]


class LeadNoteSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="created_by.full_name", read_only=True, default="")

    class Meta:
        model = LeadNote
        fields = ["id", "lead", "content", "is_pinned", "author_name", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class LeadSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default="")
    branch_name = serializers.CharField(source="branch.name", read_only=True, default="")
    notes_count = serializers.SerializerMethodField()
    follow_up_recommendation = serializers.SerializerMethodField()

    class Meta:
        model = Lead
        fields = [
            "id", "first_name", "last_name", "full_name", "email", "phone",
            "company_name", "job_title", "website", "industry", "city", "country",
            "source", "source_ref", "status", "priority", "score", "estimated_value",
            "assigned_to", "assigned_to_name", "branch", "branch_name",
            "next_follow_up", "first_contacted_at", "response_time_minutes",
            "last_activity_at", "is_inactive", "converted_at",
            "converted_customer", "converted_deal", "tags", "notes", "custom_data",
            "notes_count", "follow_up_recommendation", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "converted_at", "converted_customer", "converted_deal",
            "response_time_minutes", "created_at", "updated_at",
        ]

    def get_notes_count(self, obj):
        return obj.note_entries.count()

    def get_follow_up_recommendation(self, obj):
        if obj.status in ("converted", "lost", "unqualified"):
            return None
        if obj.is_inactive:
            return "Lead inactive for 14+ days — send re-engagement sequence."
        if obj.status == "new" and not obj.first_contacted_at:
            return "Priority: Contact within 2 hours to maximize conversion."
        if obj.score >= 70:
            return "High-intent lead — schedule discovery call or send tailored proposal."
        return "Schedule structured check-in call and share relevant case study."


class LeadAssignmentRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadAssignmentRule
        fields = [
            "id", "name", "strategy", "source_filter", "assignees",
            "last_assigned_index", "is_active", "created_at",
        ]
        read_only_fields = ["id", "last_assigned_index", "created_at"]
