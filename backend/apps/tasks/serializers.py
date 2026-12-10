from rest_framework import serializers
from apps.tasks.models import Activity, Task, TaskAttachment, TaskComment


class TaskCommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="created_by.full_name", read_only=True, default="")

    class Meta:
        model = TaskComment
        fields = ["id", "task", "content", "author_name", "created_at"]
        read_only_fields = ["id", "created_at"]


class TaskAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskAttachment
        fields = ["id", "task", "file", "file_name", "file_size", "created_at"]
        read_only_fields = ["id", "file_size", "created_at"]


class TaskSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default="")
    lead_name = serializers.CharField(source="lead.full_name", read_only=True, default="")
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")
    contact_name = serializers.CharField(source="contact.full_name", read_only=True, default="")
    deal_title = serializers.CharField(source="deal.title", read_only=True, default="")
    is_overdue = serializers.ReadOnlyField()
    comments_count = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "id", "title", "description", "task_type", "priority", "status",
            "due_date", "reminder_at", "completed_at", "is_recurring", "recurrence_rule",
            "is_overdue", "assigned_to", "assigned_to_name", "lead", "lead_name",
            "customer", "customer_name", "contact", "contact_name", "deal", "deal_title",
            "comments_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "completed_at", "created_at", "updated_at"]

    def get_comments_count(self, obj):
        return obj.comments.count()


class ActivitySerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="created_by.full_name", read_only=True, default="")
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")
    lead_name = serializers.CharField(source="lead.full_name", read_only=True, default="")
    deal_title = serializers.CharField(source="deal.title", read_only=True, default="")

    class Meta:
        model = Activity
        fields = [
            "id", "title", "activity_type", "description", "duration_minutes",
            "outcome", "performed_at", "lead", "lead_name", "customer", "customer_name",
            "contact", "deal", "deal_title", "user_name", "created_at",
        ]
        read_only_fields = ["id", "created_at"]
