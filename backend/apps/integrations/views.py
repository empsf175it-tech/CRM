import json
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import record_audit_log
from apps.core.mixins import TenantScopedMixin
from apps.core.models import AuditLog
from apps.core.permissions import HasModulePermission, user_has_permission
from apps.integrations.models import (
    APIKey,
    CustomField,
    CustomFieldValue,
    CustomModule,
    CustomModuleRecord,
    IntegrationConfiguration,
)
from apps.integrations.serializers import (
    APIKeySerializer,
    AuditLogSerializer,
    CustomFieldSerializer,
    CustomFieldValueSerializer,
    CustomModuleRecordSerializer,
    CustomModuleSerializer,
    IntegrationConfigurationSerializer,
)


class IntegrationConfigurationViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = IntegrationConfiguration.objects.all()
    serializer_class = IntegrationConfigurationSerializer
    permission_module = "integrations"
    filterset_fields = ["provider", "is_active"]

    @action(detail=False, methods=["post"], url_path="upsert")
    def upsert(self, request):
        company = self.get_active_company()
        provider = request.data.get("provider")
        if not provider:
            return Response({"detail": "provider is required."}, status=400)
        existing = IntegrationConfiguration.objects.filter(company=company, provider=provider).first()
        if existing:
            ser = self.get_serializer(existing, data=request.data, partial=True)
            ser.is_valid(raise_exception=True)
            ser.save(updated_by=request.user)
            return Response(ser.data)
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save(company=company, branch=request.user.branch, created_by=request.user, updated_by=request.user)
        return Response(ser.data, status=status.HTTP_201_CREATED)


class APIKeyViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = APIKey.objects.select_related("owner").all()
    serializer_class = APIKeySerializer
    permission_module = "integrations"

    def create(self, request, *args, **kwargs):
        name = (request.data.get("name") or "").strip()
        if not name:
            return Response({"detail": "API key name is required."}, status=400)
        scopes = request.data.get("scopes", ["read", "write"])
        key_obj, raw_key = APIKey.generate(
            company=self.get_active_company(),
            owner=request.user,
            name=name,
            scopes=scopes,
            branch=request.user.branch,
        )
        record_audit_log(
            action="create",
            resource_type="APIKey",
            resource_id=key_obj.id,
            resource_name=key_obj.name,
            user=request.user,
            company=self.get_active_company(),
            request=request,
        )
        data = APIKeySerializer(key_obj).data
        data["raw_key"] = raw_key  # Shown ONCE on creation only!
        return Response(data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def revoke(self, request, pk=None):
        key_obj = self.get_object()
        key_obj.is_active = False
        key_obj.save(update_fields=["is_active", "updated_at"])
        return Response({"detail": "API key revoked."})


class CustomFieldViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = CustomField.objects.all()
    serializer_class = CustomFieldSerializer
    permission_module = "settings"
    filterset_fields = ["module", "is_active"]


class CustomFieldValueViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = CustomFieldValue.objects.select_related("custom_field").all()
    serializer_class = CustomFieldValueSerializer
    permission_module = "settings"
    filterset_fields = ["custom_field", "record_id"]


class CustomModuleViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = CustomModule.objects.all()
    serializer_class = CustomModuleSerializer
    permission_module = "settings"


class CustomModuleRecordViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = CustomModuleRecord.objects.select_related("module").all()
    serializer_class = CustomModuleRecordSerializer
    permission_module = "settings"
    filterset_fields = ["module"]
    search_fields = ["title"]


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated, HasModulePermission]
    permission_module = "audit_logs"
    filterset_fields = ["action", "resource_type", "user"]
    search_fields = ["resource_name", "resource_type", "user__email"]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.role_slug == "super_admin":
            return AuditLog.objects.select_related("user").filter(company=user.company) if user.company_id else AuditLog.objects.select_related("user").all()
        return AuditLog.objects.select_related("user").filter(company=user.company)


class GlobalSearchView(APIView):
    """
    Global search across Leads, Customers, Contacts, Deals, Tasks, Invoices,
    Support Tickets, Documents, and Employees — strictly scoped by tenant & RBAC.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        category = (request.query_params.get("category") or "all").lower()
        if len(q) < 2:
            return Response({"query": q, "results": {}, "total": 0})

        user = request.user
        company = user.company
        if not company:
            return Response({"query": q, "results": {}, "total": 0})

        results = {}
        total = 0

        if category in ("all", "leads") and user_has_permission(user, "leads", "view"):
            from apps.leads.models import Lead

            qs = Lead.objects.filter(company=company).filter(
                Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(email__icontains=q) | Q(company_name__icontains=q)
            )[:6]
            results["leads"] = [
                {"id": str(x.id), "title": x.full_name, "subtitle": f"{x.company_name} • {x.status}", "route": f"#leads/{x.id}"}
                for x in qs
            ]
            total += len(results["leads"])

        if category in ("all", "customers") and user_has_permission(user, "customers", "view"):
            from apps.customers.models import Customer

            qs = Customer.objects.filter(company=company).filter(
                Q(name__icontains=q) | Q(email__icontains=q) | Q(industry__icontains=q)
            )[:6]
            results["customers"] = [
                {"id": str(x.id), "title": x.name, "subtitle": f"{x.industry or x.customer_type} • ${x.lifetime_value:,.0f}", "route": f"#customers/{x.id}"}
                for x in qs
            ]
            total += len(results["customers"])

        if category in ("all", "contacts") and user_has_permission(user, "contacts", "view"):
            from apps.contacts.models import Contact

            qs = Contact.objects.filter(company=company).filter(
                Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q)
            )[:6]
            results["contacts"] = [
                {"id": str(x.id), "title": x.full_name, "subtitle": x.email or x.phone, "route": "#contacts"}
                for x in qs
            ]
            total += len(results["contacts"])

        if category in ("all", "deals") and user_has_permission(user, "deals", "view"):
            from apps.deals.models import Deal

            qs = Deal.objects.filter(company=company).filter(
                Q(title__icontains=q) | Q(customer__name__icontains=q)
            )[:6]
            results["deals"] = [
                {"id": str(x.id), "title": x.title, "subtitle": f"${x.value:,.0f} • {x.status}", "route": "#deals"}
                for x in qs
            ]
            total += len(results["deals"])

        if category in ("all", "tasks") and user_has_permission(user, "tasks", "view"):
            from apps.tasks.models import Task

            qs = Task.objects.filter(company=company).filter(Q(title__icontains=q) | Q(description__icontains=q))[:6]
            results["tasks"] = [
                {"id": str(x.id), "title": x.title, "subtitle": f"{x.priority.upper()} • {x.status}", "route": "#tasks"}
                for x in qs
            ]
            total += len(results["tasks"])

        if category in ("all", "invoices") and user_has_permission(user, "invoices", "view"):
            from apps.finance.models import Invoice

            qs = Invoice.objects.filter(company=company).filter(
                Q(invoice_number__icontains=q) | Q(customer__name__icontains=q)
            )[:6]
            results["invoices"] = [
                {"id": str(x.id), "title": x.invoice_number, "subtitle": f"{x.customer.name} • ${x.total_amount:,.2f}", "route": "#finance"}
                for x in qs
            ]
            total += len(results["invoices"])

        if category in ("all", "tickets") and user_has_permission(user, "tickets", "view"):
            from apps.support.models import SupportTicket

            qs = SupportTicket.objects.filter(company=company).filter(
                Q(ticket_number__icontains=q) | Q(subject__icontains=q)
            )[:6]
            results["tickets"] = [
                {"id": str(x.id), "title": f"{x.ticket_number}: {x.subject}", "subtitle": f"{x.priority} • {x.status}", "route": "#support"}
                for x in qs
            ]
            total += len(results["tickets"])

        if category in ("all", "documents") and user_has_permission(user, "documents", "view"):
            from apps.documents.models import Document

            qs = Document.objects.filter(company=company).filter(
                Q(title__icontains=q) | Q(file_name__icontains=q)
            )[:6]
            results["documents"] = [
                {"id": str(x.id), "title": x.title, "subtitle": x.file_name, "route": "#documents"}
                for x in qs
            ]
            total += len(results["documents"])

        if category in ("all", "employees") and user_has_permission(user, "employees", "view"):
            from apps.accounts.models import User

            qs = User.objects.filter(company=company, is_active=True).filter(
                Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(email__icontains=q) | Q(job_title__icontains=q)
            )[:6]
            results["employees"] = [
                {"id": str(x.id), "title": x.full_name, "subtitle": f"{x.job_title or x.role_slug} • {x.email}", "route": "#employees"}
                for x in qs
            ]
            total += len(results["employees"])

        return Response({"query": q, "total": total, "results": results})


class BackupExportView(APIView):
    """Exports a tenant-scoped JSON backup snapshot for authorized administrators."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not (request.user.is_superuser or request.user.role_slug in ("super_admin", "company_admin")):
            raise PermissionDenied("Only company administrators can export backups.")

        company = request.user.company
        from apps.contacts.models import Contact
        from apps.customers.models import Customer
        from apps.deals.models import Deal
        from apps.finance.models import Invoice
        from apps.leads.models import Lead
        from apps.support.models import SupportTicket
        from apps.tasks.models import Task

        snapshot = {
            "exported_at": timezone.now().isoformat(),
            "company": {"id": str(company.id), "name": company.name, "currency": company.default_currency},
            "counts": {
                "leads": Lead.objects.filter(company=company).count(),
                "customers": Customer.objects.filter(company=company).count(),
                "contacts": Contact.objects.filter(company=company).count(),
                "deals": Deal.objects.filter(company=company).count(),
                "tasks": Task.objects.filter(company=company).count(),
                "tickets": SupportTicket.objects.filter(company=company).count(),
                "invoices": Invoice.objects.filter(company=company).count(),
            },
            "leads": list(Lead.objects.filter(company=company).values("first_name", "last_name", "email", "company_name", "status", "source", "score")),
            "customers": list(Customer.objects.filter(company=company).values("name", "email", "industry", "status", "health_score")),
            "deals": list(Deal.objects.filter(company=company).values("title", "status", "probability")),
        }
        record_audit_log(
            action="export",
            resource_type="CompanyBackup",
            resource_name=company.name,
            user=request.user,
            company=company,
            request=request,
        )
        resp = HttpResponse(json.dumps(snapshot, indent=2, default=str), content_type="application/json")
        resp["Content-Disposition"] = f'attachment; filename="meridian_backup_{company.slug}.json"'
        return resp
