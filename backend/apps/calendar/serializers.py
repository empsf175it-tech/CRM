from rest_framework import serializers
from apps.calendar.models import CalendarEvent, Meeting


class CalendarEventSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source="owner.full_name", read_only=True, default="")
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")
    deal_title = serializers.CharField(source="deal.title", read_only=True, default="")

    class Meta:
        model = CalendarEvent
        fields = [
            "id", "title", "description", "event_type", "start_time", "end_time",
            "all_day", "location", "color", "is_recurring", "recurrence_rule",
            "reminder_minutes", "owner", "owner_name", "attendees",
            "lead", "customer", "customer_name", "deal", "deal_title",
            "external_google_id", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        start = attrs.get("start_time") or getattr(self.instance, "start_time", None)
        end = attrs.get("end_time") or getattr(self.instance, "end_time", None)
        if start and end and end < start:
            raise serializers.ValidationError({"end_time": "End time must be after start time."})
        return attrs


class MeetingSerializer(serializers.ModelSerializer):
    organizer_name = serializers.CharField(source="organizer.full_name", read_only=True, default="")
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")
    contact_name = serializers.CharField(source="contact.full_name", read_only=True, default="")
    deal_title = serializers.CharField(source="deal.title", read_only=True, default="")

    class Meta:
        model = Meeting
        fields = [
            "id", "title", "agenda", "meeting_notes", "start_time", "end_time",
            "location", "meeting_link", "status", "organizer", "organizer_name",
            "attendees", "lead", "customer", "customer_name", "contact", "contact_name",
            "deal", "deal_title", "calendar_event", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "calendar_event", "created_at", "updated_at"]

    def validate(self, attrs):
        start = attrs.get("start_time") or getattr(self.instance, "start_time", None)
        end = attrs.get("end_time") or getattr(self.instance, "end_time", None)
        if start and end and end < start:
            raise serializers.ValidationError({"end_time": "End time must be after start time."})
        return attrs
