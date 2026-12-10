from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.core.models import TenantModel


class EmployeeProfile(TenantModel):
    STATUS_CHOICES = [
        ("active", "Active"),
        ("on_leave", "On Leave"),
        ("probation", "Probation"),
        ("inactive", "Inactive"),
    ]
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="employee_profile"
    )
    employee_code = models.CharField(max_length=40, blank=True, default="", db_index=True)
    hire_date = models.DateField(default=timezone.localdate)
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="direct_report_profiles",
    )
    employment_status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="active")
    monthly_sales_target = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    skills = models.JSONField(default=list, blank=True)
    bio = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["user__first_name", "user__last_name"]

    def save(self, *args, **kwargs):
        if not self.employee_code and self.company_id:
            cnt = EmployeeProfile.all_objects.filter(company_id=self.company_id).count() + 1
            self.employee_code = f"EMP-{cnt:04d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.employee_code} — {self.user.full_name}"


class AttendanceRecord(TenantModel):
    STATUS_CHOICES = [
        ("present", "Present"),
        ("remote", "Remote"),
        ("late", "Late"),
        ("half_day", "Half Day"),
        ("on_leave", "On Leave"),
        ("absent", "Absent"),
    ]
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attendance_records"
    )
    date = models.DateField(default=timezone.localdate, db_index=True)
    check_in = models.DateTimeField(null=True, blank=True)
    check_out = models.DateTimeField(null=True, blank=True)
    work_hours = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="present")
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "employee", "date"],
                condition=models.Q(is_deleted=False),
                name="unique_attendance_per_day",
            )
        ]
