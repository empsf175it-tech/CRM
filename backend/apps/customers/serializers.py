from rest_framework import serializers
from apps.customers.models import (
    Customer,
    CustomerCategory,
    CustomerNote,
    CustomerRelationship,
    CustomerSegment,
)


class CustomerCategorySerializer(serializers.ModelSerializer):
    customer_count = serializers.SerializerMethodField()

    class Meta:
        model = CustomerCategory
        fields = ["id", "name", "color", "description", "customer_count", "created_at"]
        read_only_fields = ["id", "created_at"]

    def get_customer_count(self, obj):
        return obj.customers.filter(is_deleted=False).count()


class CustomerSegmentSerializer(serializers.ModelSerializer):
    matched_count = serializers.SerializerMethodField()

    class Meta:
        model = CustomerSegment
        fields = ["id", "name", "description", "rules", "is_dynamic", "matched_count", "created_at"]
        read_only_fields = ["id", "created_at"]

    def get_matched_count(self, obj):
        qs = Customer.objects.filter(company=obj.company)
        rules = obj.rules or {}
        if rules.get("min_ltv"):
            qs = qs.filter(lifetime_value__gte=rules["min_ltv"])
        if rules.get("industry"):
            qs = qs.filter(industry__icontains=rules["industry"])
        if rules.get("churn_risk"):
            qs = qs.filter(churn_risk=rules["churn_risk"])
        if rules.get("status"):
            qs = qs.filter(status=rules["status"])
        return qs.count()


class CustomerNoteSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="created_by.full_name", read_only=True, default="")

    class Meta:
        model = CustomerNote
        fields = ["id", "customer", "content", "is_pinned", "author_name", "created_at"]
        read_only_fields = ["id", "created_at"]


class CustomerRelationshipSerializer(serializers.ModelSerializer):
    from_customer_name = serializers.CharField(source="from_customer.name", read_only=True)
    to_customer_name = serializers.CharField(source="to_customer.name", read_only=True)

    class Meta:
        model = CustomerRelationship
        fields = [
            "id", "from_customer", "from_customer_name", "to_customer",
            "to_customer_name", "relationship_type", "notes", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class CustomerSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True, default="")
    segment_name = serializers.CharField(source="segment.name", read_only=True, default="")
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default="")
    parent_customer_name = serializers.CharField(source="parent_customer.name", read_only=True, default="")
    contacts_count = serializers.SerializerMethodField()
    deals_count = serializers.SerializerMethodField()
    open_tickets_count = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = [
            "id", "name", "customer_type", "email", "phone", "website", "industry",
            "company_size", "annual_revenue", "tax_number", "address", "city", "state",
            "country", "postal_code", "category", "category_name", "segment", "segment_name",
            "parent_customer", "parent_customer_name", "assigned_to", "assigned_to_name",
            "branch", "status", "journey_stage", "lifetime_value", "health_score",
            "engagement_score", "churn_risk", "last_interaction_at", "tags", "notes",
            "custom_data", "contacts_count", "deals_count", "open_tickets_count",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_contacts_count(self, obj):
        return obj.contacts.filter(is_deleted=False).count()

    def get_deals_count(self, obj):
        return obj.deals.filter(is_deleted=False).count()

    def get_open_tickets_count(self, obj):
        return obj.tickets.filter(is_deleted=False, status__in=["new", "open", "in_progress"]).count()
