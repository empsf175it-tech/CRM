from rest_framework import serializers
from apps.support.models import KnowledgeBaseArticle, SupportTicket, TicketComment


class TicketCommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.full_name", read_only=True, default="")

    class Meta:
        model = TicketComment
        fields = [
            "id", "ticket", "author", "author_name", "content",
            "is_internal", "attachment", "created_at",
        ]
        read_only_fields = ["id", "author", "created_at"]


class SupportTicketSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")
    contact_name = serializers.CharField(source="contact.full_name", read_only=True, default="")
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default="")
    comments_count = serializers.SerializerMethodField()

    class Meta:
        model = SupportTicket
        fields = [
            "id", "ticket_number", "subject", "description", "status", "priority",
            "category", "customer", "customer_name", "contact", "contact_name",
            "assigned_to", "assigned_to_name", "first_response_at", "response_time_minutes",
            "resolved_at", "sla_due_at", "satisfaction_rating", "customer_feedback",
            "tags", "comments_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "ticket_number", "first_response_at", "response_time_minutes", "resolved_at", "created_at", "updated_at"]

    def get_comments_count(self, obj):
        return obj.comments.count()


class KnowledgeBaseArticleSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="created_by.full_name", read_only=True, default="")

    class Meta:
        model = KnowledgeBaseArticle
        fields = [
            "id", "title", "slug", "category", "summary", "content", "tags",
            "is_published", "views_count", "helpful_count", "author_name",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "slug", "views_count", "helpful_count", "created_at", "updated_at"]
