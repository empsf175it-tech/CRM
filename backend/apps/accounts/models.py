import secrets
import uuid
from datetime import timedelta
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone
from apps.core.models import TimestampedModel
from apps.core.permissions import ROLE_DEFAULT_PERMISSIONS


class CRMPermission(TimestampedModel):
    code = models.CharField(max_length=100, unique=True, db_index=True)
    module = models.CharField(max_length=60, db_index=True)
    action = models.CharField(max_length=40)
    description = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["module", "action"]

    def __str__(self):
        return self.code


class Role(TimestampedModel):
    SYSTEM_ROLES = [
        ("super_admin", "Super Administrator"),
        ("company_admin", "Company Administrator"),
        ("branch_manager", "Branch Manager"),
        ("sales_manager", "Sales Manager"),
        ("sales_executive", "Sales Executive"),
        ("marketing_manager", "Marketing Manager"),
        ("support_agent", "Support Agent"),
        ("finance_manager", "Finance Manager"),
        ("employee", "Employee"),
        ("read_only", "Read-Only User"),
    ]

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="roles",
        help_text="Null for global system role templates; set for company-specific custom roles.",
    )
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, db_index=True)
    description = models.TextField(blank=True, default="")
    is_system = models.BooleanField(default=False)
    is_branch_scoped = models.BooleanField(default=False)
    permissions = models.ManyToManyField(CRMPermission, blank=True, related_name="roles")

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "slug"],
                name="unique_role_slug_per_company",
            )
        ]

    def __str__(self):
        return self.name

    def get_permission_codes(self):
        db_codes = set(self.permissions.values_list("code", flat=True))
        if db_codes:
            return db_codes
        return set(ROLE_DEFAULT_PERMISSIONS.get(self.slug, []))


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Users must have an email address.")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_email_verified", True)
        extra_fields.setdefault("role_slug", "super_admin")
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, db_index=True)
    first_name = models.CharField(max_length=100, blank=True, default="")
    last_name = models.CharField(max_length=100, blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    job_title = models.CharField(max_length=120, blank=True, default="")
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True)

    # Multi-tenant & organizational hierarchy
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="users",
        db_index=True,
    )
    branch = models.ForeignKey(
        "companies.Branch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
        db_index=True,
    )
    department = models.ForeignKey(
        "companies.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
    )

    # RBAC
    role = models.ForeignKey(
        Role, on_delete=models.SET_NULL, null=True, blank=True, related_name="users"
    )
    role_slug = models.CharField(max_length=64, default="employee", db_index=True)
    is_branch_restricted = models.BooleanField(default=False)

    # Account & Security Status
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False)
    two_factor_enabled = models.BooleanField(default=False)
    two_factor_secret = models.CharField(max_length=128, blank=True, default="")
    failed_login_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    date_joined = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UserManager()

    class Meta:
        ordering = ["first_name", "last_name", "email"]
        indexes = [
            models.Index(fields=["company", "role_slug"]),
            models.Index(fields=["company", "is_active"]),
        ]

    @property
    def full_name(self) -> str:
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.email

    def is_locked(self) -> bool:
        return bool(self.locked_until and self.locked_until > timezone.now())

    def get_effective_permissions(self) -> set:
        if self.is_superuser or self.role_slug == "super_admin":
            return set(ROLE_DEFAULT_PERMISSIONS["super_admin"])
        if self.role:
            return self.role.get_permission_codes()
        return set(ROLE_DEFAULT_PERMISSIONS.get(self.role_slug, []))

    def __str__(self):
        return f"{self.full_name} <{self.email}>"


class UserPreference(TimestampedModel):
    THEME_CHOICES = [
        ("light", "Light"),
        ("dark", "Dark"),
        ("system", "System"),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="preferences")
    theme = models.CharField(max_length=16, choices=THEME_CHOICES, default="dark")
    accent_color = models.CharField(max_length=24, default="#6366f1")
    sidebar_collapsed = models.BooleanField(default=False)
    language = models.CharField(max_length=16, default="en")
    timezone = models.CharField(max_length=64, default="UTC")
    currency = models.CharField(max_length=10, default="USD")
    dashboard_layout = models.JSONField(default=list, blank=True)
    notification_settings = models.JSONField(default=dict, blank=True)
    saved_filters = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return f"Preferences for {self.user.email}"


class UserSession(TimestampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sessions")
    session_token = models.CharField(max_length=128, unique=True, db_index=True)
    device_name = models.CharField(max_length=160, blank=True, default="Unknown Device")
    browser = models.CharField(max_length=120, blank=True, default="")
    os_name = models.CharField(max_length=120, blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    last_activity = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-last_activity"]


class LoginHistory(TimestampedModel):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name="login_history"
    )
    email_attempted = models.EmailField(db_index=True)
    success = models.BooleanField(default=False, db_index=True)
    failure_reason = models.CharField(max_length=200, blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True, default="")
    device_info = models.CharField(max_length=160, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Login Histories"


class EmailVerificationToken(TimestampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="email_tokens")
    token = models.CharField(max_length=128, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    @classmethod
    def create_for_user(cls, user):
        return cls.objects.create(
            user=user,
            token=secrets.token_urlsafe(36),
            expires_at=timezone.now() + timedelta(hours=24),
        )

    @property
    def is_valid(self):
        return self.used_at is None and self.expires_at > timezone.now()


class PasswordResetToken(TimestampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reset_tokens")
    token = models.CharField(max_length=128, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    @classmethod
    def create_for_user(cls, user):
        return cls.objects.create(
            user=user,
            token=secrets.token_urlsafe(36),
            expires_at=timezone.now() + timedelta(hours=1),
        )

    @property
    def is_valid(self):
        return self.used_at is None and self.expires_at > timezone.now()
