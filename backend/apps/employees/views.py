from decimal import Decimal
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import User
from apps.core.mixins import TenantScopedMixin
from apps.employees.models import AttendanceRecord, EmployeeProfile


class EmployeeProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    job_title = serializers.CharField(source="user.job_title", read_only=True)
    role_slug = serializers.CharField(source="user.role_slug", read_only=True)
    branch_name = serializers.CharField(source="user.branch.name", read_only=True, default="")
    department_name = serializers.CharField(source="user.department.name", read_only=True, default="")
    manager_name = serializers.CharField(source="manager.full_name", read_only=True, default="")

    class Meta:
        model = EmployeeProfile
        fields = [
            "id", "user", "full_name", "email", "phone", "job_title", "role_slug",
            "branch_name", "department_name", "employee_code", "hire_date",
            "manager", "manager_name", "employment_status", "monthly_sales_target",
            "skills", "bio", "created_at",
        ]
        read_only_fields = ["id", "employee_code", "created_at"]


class AttendanceRecordSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = [
            "id", "employee", "employee_name", "date", "check_in", "check_out",
            "work_hours", "status", "notes", "created_at",
        ]
        read_only_fields = ["id", "work_hours", "created_at"]


class EmployeeViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = EmployeeProfile.objects.select_related(
        "user", "user__branch", "user__department", "manager"
    ).all()
    serializer_class = EmployeeProfileSerializer
    permission_module = "employees"
    filterset_fields = ["employment_status", "user__role_slug", "user__department", "user__branch"]
    search_fields = ["employee_code", "user__first_name", "user__last_name", "user__email", "user__job_title"]

    @action(detail=False, methods=["get"])
    def performance(self, request):
        """Real employee productivity & sales comparison report from live CRM tables."""
        company = self.get_active_company()
        users = User.objects.filter(company=company, is_active=True).select_related("department", "branch")
        from apps.deals.models import Deal
        from apps.leads.models import Lead
        from apps.support.models import SupportTicket
        from apps.tasks.models import Task

        rows = []
        for u in users:
            deals_won = Deal.objects.filter(company=company, assigned_to=u, status="won")
            revenue = deals_won.aggregate(s=Sum("value"))["s"] or Decimal("0.00")
            open_deals = Deal.objects.filter(company=company, assigned_to=u, status="open").count()
            leads_assigned = Lead.objects.filter(company=company, assigned_to=u).count()
            leads_converted = Lead.objects.filter(company=company, assigned_to=u, status="converted").count()
            tasks_done = Task.objects.filter(company=company, assigned_to=u, status="completed").count()
            tasks_pending = Task.objects.filter(company=company, assigned_to=u, status__in=["todo", "in_progress"]).count()
            tickets_resolved = SupportTicket.objects.filter(company=company, assigned_to=u, status__in=["resolved", "closed"]).count()
            profile = getattr(u, "employee_profile", None)
            target = float(profile.monthly_sales_target) if profile else 0.0
            attainment = round((float(revenue) / target) * 100, 1) if target > 0 else 0.0

            rows.append({
                "user_id": str(u.id),
                "full_name": u.full_name,
                "email": u.email,
                "role_slug": u.role_slug,
                "job_title": u.job_title,
                "department": u.department.name if u.department else "",
                "branch": u.branch.name if u.branch else "",
                "deals_won": deals_won.count(),
                "revenue": float(revenue),
                "open_deals": open_deals,
                "leads_assigned": leads_assigned,
                "leads_converted": leads_converted,
                "tasks_completed": tasks_done,
                "tasks_pending": tasks_pending,
                "tickets_resolved": tickets_resolved,
                "monthly_target": target,
                "target_attainment_pct": attainment,
            })
        rows.sort(key=lambda r: r["revenue"], reverse=True)
        return Response(rows)


class AttendanceViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = AttendanceRecord.objects.select_related("employee").all()
    serializer_class = AttendanceRecordSerializer
    permission_module = "employees"
    filterset_fields = ["employee", "date", "status"]

    @action(detail=False, methods=["post"], url_path="check-in")
    def check_in(self, request):
        today = timezone.localdate()
        rec, created = AttendanceRecord.objects.get_or_create(
            company=self.get_active_company(),
            employee=request.user,
            date=today,
            defaults={
                "branch": request.user.branch,
                "created_by": request.user,
                "updated_by": request.user,
                "check_in": timezone.now(),
                "status": request.data.get("status", "present"),
            },
        )
        if not created and not rec.check_in:
            rec.check_in = timezone.now()
            rec.save(update_fields=["check_in"])
        return Response(AttendanceRecordSerializer(rec).data)

    @action(detail=False, methods=["post"], url_path="check-out")
    def check_out(self, request):
        today = timezone.localdate()
        rec = AttendanceRecord.objects.filter(
            company=self.get_active_company(), employee=request.user, date=today
        ).first()
        if not rec:
            return Response({"detail": "No check-in found for today."}, status=400)
        rec.check_out = timezone.now()
        if rec.check_in:
            hrs = (rec.check_out - rec.check_in).total_seconds() / 3600
            rec.work_hours = Decimal(f"{max(0.0, hrs):.2f}")
        rec.save(update_fields=["check_out", "work_hours", "updated_at"])
        return Response(AttendanceRecordSerializer(rec).data)
