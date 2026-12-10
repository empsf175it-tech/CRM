from rest_framework import serializers
from apps.companies.models import Company, Branch, Department, Team


class CompanySerializer(serializers.ModelSerializer):
    branch_count = serializers.SerializerMethodField()
    user_count = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = [
            "id", "name", "slug", "industry", "email", "phone", "website", "logo",
            "address_line1", "address_line2", "city", "state", "country", "postal_code",
            "tax_id", "default_currency", "default_tax_rate", "timezone", "language",
            "invoice_prefix", "settings_json", "is_active", "branch_count", "user_count",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "slug", "created_at", "updated_at"]

    def get_branch_count(self, obj):
        return obj.branches.count()

    def get_user_count(self, obj):
        return obj.users.filter(is_active=True).count()


class BranchSerializer(serializers.ModelSerializer):
    manager_name = serializers.CharField(source="manager.full_name", read_only=True, default="")
    company_name = serializers.CharField(source="company.name", read_only=True)

    class Meta:
        model = Branch
        fields = [
            "id", "company", "company_name", "name", "code", "email", "phone",
            "address", "city", "state", "country", "postal_code",
            "manager", "manager_name", "is_headquarters", "is_active",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "company", "created_at", "updated_at"]


class DepartmentSerializer(serializers.ModelSerializer):
    head_name = serializers.CharField(source="head.full_name", read_only=True, default="")
    branch_name = serializers.CharField(source="branch.name", read_only=True, default="")

    class Meta:
        model = Department
        fields = [
            "id", "company", "branch", "branch_name", "name", "code", "description",
            "head", "head_name", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "company", "created_at", "updated_at"]


class TeamSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source="lead.full_name", read_only=True, default="")
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = [
            "id", "company", "branch", "department", "department_name",
            "name", "description", "lead", "lead_name", "members", "member_count",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "company", "created_at", "updated_at"]

    def get_member_count(self, obj):
        return obj.members.count()
