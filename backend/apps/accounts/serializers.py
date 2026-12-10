from django.contrib.auth import password_validation
from rest_framework import serializers
from apps.accounts.models import (
    CRMPermission,
    LoginHistory,
    Role,
    User,
    UserPreference,
    UserSession,
)


class CRMPermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CRMPermission
        fields = ["id", "code", "module", "action", "description"]


class RoleSerializer(serializers.ModelSerializer):
    permission_codes = serializers.SerializerMethodField()
    permissions = serializers.SlugRelatedField(
        many=True,
        slug_field="code",
        queryset=CRMPermission.objects.all(),
        required=False,
    )

    class Meta:
        model = Role
        fields = [
            "id", "company", "name", "slug", "description",
            "is_system", "is_branch_scoped", "permissions", "permission_codes",
            "created_at",
        ]
        read_only_fields = ["id", "company", "is_system", "created_at"]

    def get_permission_codes(self, obj):
        return sorted(obj.get_permission_codes())


class UserPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPreference
        fields = [
            "theme", "accent_color", "sidebar_collapsed", "language",
            "timezone", "currency", "dashboard_layout",
            "notification_settings", "saved_filters", "updated_at",
        ]


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()
    company_name = serializers.CharField(source="company.name", read_only=True, default="")
    branch_name = serializers.CharField(source="branch.name", read_only=True, default="")
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    role_name = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()
    preferences = UserPreferenceSerializer(read_only=True)
    password = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "full_name", "phone",
            "job_title", "avatar", "company", "company_name", "branch", "branch_name",
            "department", "department_name", "role", "role_slug", "role_name",
            "is_branch_restricted", "is_active", "is_email_verified",
            "two_factor_enabled", "last_login", "last_login_ip", "date_joined",
            "permissions", "preferences", "password",
        ]
        read_only_fields = [
            "id", "company", "is_email_verified", "two_factor_enabled",
            "last_login", "last_login_ip", "date_joined",
        ]

    def get_role_name(self, obj):
        if obj.role:
            return obj.role.name
        role_map = dict(Role.SYSTEM_ROLES)
        return role_map.get(obj.role_slug, obj.role_slug.replace("_", " ").title())

    def get_permissions(self, obj):
        return sorted(obj.get_effective_permissions())

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        if not password:
            raise serializers.ValidationError({"password": "Password is required when creating a user."})
        password_validation.validate_password(password)
        user = User.objects.create_user(password=password, **validated_data)
        UserPreference.objects.get_or_create(user=user)
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if password:
            password_validation.validate_password(password, instance)
            instance.set_password(password)
        instance.save()
        return instance


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)
    company_name = serializers.CharField(max_length=200)
    industry = serializers.CharField(max_length=120, required=False, allow_blank=True, default="Technology")
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value.lower()

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    otp_code = serializers.CharField(required=False, allow_blank=True, default="")


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_new_password(self, value):
        password_validation.validate_password(value, self.context["request"].user)
        return value


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_new_password(self, value):
        password_validation.validate_password(value)
        return value


class UserSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserSession
        fields = [
            "id", "device_name", "browser", "os_name", "ip_address",
            "is_active", "last_activity", "created_at", "expires_at",
        ]


class LoginHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = LoginHistory
        fields = [
            "id", "email_attempted", "success", "failure_reason",
            "ip_address", "device_info", "created_at",
        ]
