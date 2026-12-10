import csv
import io
from django.http import HttpResponse
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.contacts.models import Contact
from apps.contacts.serializers import ContactSerializer
from apps.core.audit import record_audit_log
from apps.core.mixins import TenantScopedMixin


class ContactViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Contact.objects.select_related("customer", "assigned_to", "reports_to", "branch").all()
    serializer_class = ContactSerializer
    permission_module = "contacts"
    audit_resource_name_field = "full_name"
    action_permission_map = {"export_data": "export", "import_data": "create"}
    filterset_fields = ["customer", "assigned_to", "is_primary", "is_decision_maker"]
    search_fields = ["first_name", "last_name", "email", "phone", "mobile", "job_title", "customer__name"]
    ordering_fields = ["first_name", "last_name", "created_at"]

    @action(detail=False, methods=["get"], url_path="export")
    def export_data(self, request):
        qs = self.filter_queryset(self.get_queryset())
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="meridian_contacts.csv"'
        writer = csv.writer(resp)
        writer.writerow(["First Name", "Last Name", "Email", "Phone", "Mobile", "Job Title", "Customer", "Primary", "Decision Maker"])
        for c in qs:
            writer.writerow([
                c.first_name, c.last_name, c.email, c.phone, c.mobile,
                c.job_title, c.customer.name if c.customer else "", c.is_primary, c.is_decision_maker,
            ])
        record_audit_log(
            action="export",
            resource_type="Contact",
            resource_name=f"Exported {qs.count()} contacts",
            user=request.user,
            company=self.get_active_company(),
            request=request,
        )
        return resp

    @action(detail=False, methods=["post"], url_path="import")
    def import_data(self, request):
        uploaded = request.FILES.get("file")
        if not uploaded:
            return Response({"detail": "Upload a CSV file."}, status=400)
        decoded = uploaded.read().decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(decoded))
        company = self.get_active_company()
        created = 0
        for row in reader:
            norm = {(k or "").strip().lower().replace(" ", "_"): (v or "").strip() for k, v in row.items()}
            first = norm.get("first_name") or norm.get("name")
            if not first:
                continue
            Contact.objects.create(
                company=company,
                branch=request.user.branch,
                created_by=request.user,
                updated_by=request.user,
                first_name=first,
                last_name=norm.get("last_name", ""),
                email=norm.get("email", ""),
                phone=norm.get("phone", ""),
                mobile=norm.get("mobile", ""),
                job_title=norm.get("job_title", ""),
            )
            created += 1
        return Response({"created": created})
