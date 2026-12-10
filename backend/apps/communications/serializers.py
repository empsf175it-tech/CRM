from rest_framework import serializers
from apps.communications.models import (
    ChatMessage,
    ChatRoom,
    CommunicationLog,
    EmailLog,
    EmailTemplate,
)


class EmailTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailTemplate
        fields = [
            "id", "name", "category", "subject", "body_html", "body_text",
            "variables", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class EmailLogSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.full_name", read_only=True, default="")

    class Meta:
        model = EmailLog
        fields = [
            "id", "template", "sender", "sender_name", "to_email", "cc_emails",
            "subject", "body", "status", "error_message", "open_count", "click_count",
            "opened_at", "sent_at", "lead", "customer", "contact", "deal",
        ]
        read_only_fields = ["id", "sender", "status", "open_count", "click_count", "opened_at", "sent_at"]


class CommunicationLogSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="created_by.full_name", read_only=True, default="")
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")
    lead_name = serializers.CharField(source="lead.full_name", read_only=True, default="")

    class Meta:
        model = CommunicationLog
        fields = [
            "id", "channel", "direction", "subject", "content", "recipient_address",
            "duration_seconds", "call_outcome", "provider_status", "external_id",
            "lead", "lead_name", "customer", "customer_name", "contact", "deal",
            "author_name", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class ChatRoomSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = ChatRoom
        fields = ["id", "name", "description", "is_direct", "members", "member_count", "last_message", "created_at"]
        read_only_fields = ["id", "created_at"]

    def get_member_count(self, obj):
        return obj.members.count()

    def get_last_message(self, obj):
        msg = obj.messages.order_by("-created_at").first()
        if not msg:
            return None
        return {
            "content": msg.content[:100],
            "sender_name": msg.sender.full_name if msg.sender else "",
            "created_at": msg.created_at,
        }


class ChatMessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.full_name", read_only=True, default="")

    class Meta:
        model = ChatMessage
        fields = ["id", "room", "sender", "sender_name", "content", "created_at"]
        read_only_fields = ["id", "sender", "created_at"]
