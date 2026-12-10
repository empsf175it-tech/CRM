from rest_framework import serializers
from apps.contacts.models import Contact


class ContactSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default="")
    reports_to_name = serializers.CharField(source="reports_to.full_name", read_only=True, default="")

    class Meta:
        model = Contact
        fields = [
            "id", "customer", "customer_name", "first_name", "last_name", "full_name",
            "email", "secondary_email", "phone", "mobile", "job_title", "department_name",
            "linkedin_url", "is_primary", "is_decision_maker", "assigned_to",
            "assigned_to_name", "reports_to", "reports_to_name", "branch",
            "tags", "notes", "custom_data", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
