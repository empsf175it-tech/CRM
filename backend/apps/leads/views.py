import csv
import io
from decimal import Decimal, InvalidOperation

import openpyxl
from django.db import transaction
from django.db.models import Avg, Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.audit import record_audit_log
from apps.core.mixins import TenantScopedMixin
from apps.leads.models import Lead, LeadAssignmentRule, LeadNote, LeadSource
from apps.leads.serializers import (
    LeadAssignmentRuleSerializer,
    LeadNoteSerializer,
    LeadSerializer,
    LeadSourceSerializer,
)
from apps.leads.services import assign_lead_automatically, find_duplicate_leads


class LeadViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Lead.objects.select_related("assigned_to", "branch", "source_ref").all()
    serializer_class = LeadSerializer
    permission_module = "leads"
    audit_resource_name_field = "full_name"
    action_permission_map = {
        "export_data": "export",
        "import_data": "create",
        "convert": "edit",
        "auto_assign": "manage",
    }
    filterset_fields = ["status", "priority", "source", "assigned_to", "branch", "is_inactive"]
    search_fields = ["first_name", "last_name", "email", "phone", "company_name", "job_title", "industry"]
    ordering_fields = ["created_at", "updated_at", "score", "estimated_value", "next_follow_up", "first_name"]

    def perform_create(self, serializer):
        lead = super().perform_create(serializer)
        changed = []
        if not lead.score:
            lead.score = lead.calculate_score()
            changed.append("score")
        if not lead.assigned_to_id:
            if assign_lead_automatically(lead):
                changed.append("assigned_to")
        lead.last_activity_at = timezone.now()
        changed.append("last_activity_at")
        lead.save(update_fields=changed)

        # Trigger workflow automation & real-time notification asynchronously
        from apps.automation.engine import trigger_automations
        from apps.notifications.services import create_notification

        if lead.assigned_to_id:
            create_notification(
                company=lead.company,
                recipient=lead.assigned_to,
                category="lead",
                title="New Lead Assigned",
                message=f"Lead {lead.full_name} ({lead.company_name or lead.email}) has been assigned to you.",
                link=f"/app/#leads/{lead.id}",
            )
        trigger_automations("lead_created", lead, user=self.request.user)

    def perform_update(self, serializer):
        old_status = serializer.instance.status
        lead = super().perform_update(serializer)
        update_fields = ["last_activity_at", "is_inactive"]
        lead.last_activity_at = timezone.now()
        lead.is_inactive = False
        if old_status == "new" and lead.status != "new" and not lead.first_contacted_at:
            lead.first_contacted_at = timezone.now()
            delta = (lead.first_contacted_at - lead.created_at).total_seconds() / 60
            lead.response_time_minutes = max(0, int(delta))
            update_fields.extend(["first_contacted_at", "response_time_minutes"])
        if "score" not in serializer.validated_data:
            lead.score = lead.calculate_score()
            update_fields.append("score")
        lead.save(update_fields=update_fields)

        if old_status != lead.status:
            from apps.automation.engine import trigger_automations

            trigger_automations(
                "lead_status_changed",
                lead,
                user=self.request.user,
                extra={"old_status": old_status, "new_status": lead.status},
            )

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def convert(self, request, pk=None):
        """Convert a lead into a Customer, Contact, and optionally a Deal."""
        lead = self.get_object()
        if lead.status == "converted" and lead.converted_customer_id:
            return Response(
                {"detail": "Lead has already been converted."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        from apps.contacts.models import Contact
        from apps.customers.models import Customer
        from apps.deals.models import Deal, Pipeline, PipelineStage
        from apps.deals.services import create_default_pipeline_for_company

        customer_type = "company" if lead.company_name else "individual"
        customer = Customer.objects.create(
            company=lead.company,
            branch=lead.branch,
            created_by=request.user,
            updated_by=request.user,
            name=lead.company_name or lead.full_name,
            customer_type=customer_type,
            email=lead.email,
            phone=lead.phone,
            website=lead.website,
            industry=lead.industry,
            city=lead.city,
            country=lead.country,
            assigned_to=lead.assigned_to or request.user,
            tags=lead.tags,
            notes=lead.notes,
            health_score=80,
            engagement_score=min(100, max(50, lead.score)),
        )

        contact = Contact.objects.create(
            company=lead.company,
            branch=lead.branch,
            created_by=request.user,
            updated_by=request.user,
            customer=customer,
            first_name=lead.first_name,
            last_name=lead.last_name,
            email=lead.email,
            phone=lead.phone,
            job_title=lead.job_title,
            assigned_to=lead.assigned_to or request.user,
            is_primary=True,
        )

        deal = None
        create_deal = request.data.get("create_deal", True)
        if create_deal:
            pipeline = Pipeline.objects.filter(company=lead.company, is_default=True).first()
            if not pipeline:
                pipeline = create_default_pipeline_for_company(lead.company)
            stage = PipelineStage.objects.filter(pipeline=pipeline, is_won=False, is_lost=False).order_by("order").first()
            deal_value = request.data.get("deal_value", lead.estimated_value)
            deal = Deal.objects.create(
                company=lead.company,
                branch=lead.branch,
                created_by=request.user,
                updated_by=request.user,
                title=request.data.get("deal_title") or f"{customer.name} — Opportunity",
                customer=customer,
                contact=contact,
                pipeline=pipeline,
                stage=stage,
                value=Decimal(str(deal_value or 0)),
                probability=stage.probability if stage else 20,
                assigned_to=lead.assigned_to or request.user,
            )

        lead.status = "converted"
        lead.converted_at = timezone.now()
        lead.converted_customer = customer
        lead.converted_deal = deal
        lead.save(update_fields=["status", "converted_at", "converted_customer", "converted_deal", "updated_at"])

        record_audit_log(
            action="update",
            resource_type="LeadConversion",
            resource_id=lead.id,
            resource_name=lead.full_name,
            user=request.user,
            company=lead.company,
            changes={"customer_id": str(customer.id), "deal_id": str(deal.id) if deal else None},
            request=request,
        )

        return Response(
            {
                "detail": "Lead converted successfully.",
                "lead_id": str(lead.id),
                "customer_id": str(customer.id),
                "contact_id": str(contact.id),
                "deal_id": str(deal.id) if deal else None,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"])
    def duplicates(self, request):
        email = request.query_params.get("email", "")
        phone = request.query_params.get("phone", "")
        if email or phone:
            matches = find_duplicate_leads(self.get_active_company(), email=email, phone=phone)
            return Response(LeadSerializer(matches, many=True).data)

        # Find duplicate emails across company
        qs = self.get_queryset().exclude(email="")
        dup_emails = (
            qs.values("email")
            .annotate(cnt=Count("id"))
            .filter(cnt__gt=1)
            .values_list("email", flat=True)
        )
        dups = qs.filter(email__in=list(dup_emails)).order_by("email")
        return Response(LeadSerializer(dups, many=True).data)

    @action(detail=True, methods=["get", "post"])
    def notes(self, request, pk=None):
        lead = self.get_object()
        if request.method == "POST":
            serializer = LeadNoteSerializer(data={**request.data, "lead": str(lead.id)})
            serializer.is_valid(raise_exception=True)
            note = serializer.save(
                company=lead.company,
                branch=lead.branch,
                created_by=request.user,
                updated_by=request.user,
            )
            lead.last_activity_at = timezone.now()
            lead.save(update_fields=["last_activity_at"])
            return Response(LeadNoteSerializer(note).data, status=status.HTTP_201_CREATED)
        entries = lead.note_entries.select_related("created_by").all()
        return Response(LeadNoteSerializer(entries, many=True).data)

    @action(detail=True, methods=["get"])
    def timeline(self, request, pk=None):
        lead = self.get_object()
        from apps.tasks.models import Activity, Task

        activities = Activity.objects.filter(company=lead.company, lead=lead).order_by("-created_at")[:30]
        tasks = Task.objects.filter(company=lead.company, lead=lead).order_by("-created_at")[:20]
        notes = lead.note_entries.all()[:20]

        items = []
        for a in activities:
            items.append({
                "type": "activity",
                "title": a.title,
                "description": a.description,
                "activity_type": a.activity_type,
                "timestamp": a.created_at,
            })
        for t in tasks:
            items.append({
                "type": "task",
                "title": f"Task: {t.title}",
                "description": f"Status: {t.status} | Priority: {t.priority}",
                "timestamp": t.created_at,
            })
        for n in notes:
            items.append({
                "type": "note",
                "title": "Note Added",
                "description": n.content,
                "timestamp": n.created_at,
            })
        items.sort(key=lambda x: x["timestamp"], reverse=True)
        return Response(items)

    @action(detail=False, methods=["get"])
    def analytics(self, request):
        qs = self.get_queryset()
        total = qs.count()
        converted = qs.filter(status="converted").count()
        by_status = list(qs.values("status").annotate(count=Count("id"), value=Sum("estimated_value")))
        by_source = list(qs.values("source").annotate(count=Count("id"), converted=Count("id", filter=Q(status="converted"))))
        avg_response = qs.exclude(response_time_minutes__isnull=True).aggregate(avg=Avg("response_time_minutes"))["avg"]
        inactive_count = qs.filter(is_inactive=True).count()
        return Response({
            "total_leads": total,
            "converted_leads": converted,
            "conversion_rate": round((converted / total) * 100, 2) if total else 0,
            "avg_response_time_minutes": round(avg_response, 1) if avg_response is not None else None,
            "inactive_leads": inactive_count,
            "by_status": by_status,
            "by_source": by_source,
        })

    @action(detail=False, methods=["get"], url_path="export")
    def export_data(self, request):
        fmt = request.query_params.get("format", "csv").lower()
        qs = self.filter_queryset(self.get_queryset())
        headers = [
            "First Name", "Last Name", "Email", "Phone", "Company",
            "Job Title", "Source", "Status", "Priority", "Score", "Estimated Value", "Created At",
        ]
        rows = [
            [
                l.first_name, l.last_name, l.email, l.phone, l.company_name,
                l.job_title, l.source, l.status, l.priority, l.score,
                float(l.estimated_value), l.created_at.strftime("%Y-%m-%d %H:%M"),
            ]
            for l in qs
        ]

        record_audit_log(
            action="export",
            resource_type="Lead",
            resource_name=f"Exported {len(rows)} leads ({fmt})",
            user=request.user,
            company=self.get_active_company(),
            request=request,
        )

        if fmt == "xlsx":
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Leads"
            ws.append(headers)
            for row in rows:
                ws.append(row)
            buf = io.BytesIO()
            wb.save(buf)
            buf.seek(0)
            resp = HttpResponse(
                buf.getvalue(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            resp["Content-Disposition"] = 'attachment; filename="meridian_leads.xlsx"'
            return resp

        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="meridian_leads.csv"'
        writer = csv.writer(resp)
        writer.writerow(headers)
        writer.writerows(rows)
        return resp

    @action(detail=False, methods=["post"], url_path="import")
    def import_data(self, request):
        uploaded = request.FILES.get("file")
        if not uploaded:
            return Response({"detail": "Upload a CSV or XLSX file."}, status=400)

        company = self.get_active_company()
        created_count = 0
        skipped_duplicates = 0
        errors = []
        rows_iter = []

        if uploaded.name.lower().endswith(".xlsx"):
            wb = openpyxl.load_workbook(uploaded, read_only=True)
            ws = wb.active
            all_rows = list(ws.iter_rows(values_only=True))
            if all_rows:
                keys = [str(k or "").strip().lower().replace(" ", "_") for k in all_rows[0]]
                for r in all_rows[1:]:
                    rows_iter.append(dict(zip(keys, r)))
        else:
            decoded = uploaded.read().decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(decoded))
            for r in reader:
                rows_iter.append({(k or "").strip().lower().replace(" ", "_"): (v or "").strip() for k, v in r.items()})

        for idx, row in enumerate(rows_iter, start=2):
            first = str(row.get("first_name") or row.get("name") or "").strip()
            if not first:
                errors.append(f"Row {idx}: missing first_name.")
                continue
            email = str(row.get("email") or "").strip()
            phone = str(row.get("phone") or "").strip()
            if email and find_duplicate_leads(company, email=email).exists():
                skipped_duplicates += 1
                continue
            try:
                est = Decimal(str(row.get("estimated_value") or 0))
            except InvalidOperation:
                est = Decimal("0.00")

            lead = Lead(
                company=company,
                branch=request.user.branch,
                created_by=request.user,
                updated_by=request.user,
                first_name=first,
                last_name=str(row.get("last_name") or "").strip(),
                email=email,
                phone=phone,
                company_name=str(row.get("company") or row.get("company_name") or "").strip(),
                job_title=str(row.get("job_title") or "").strip(),
                source=str(row.get("source") or "other").lower() if str(row.get("source") or "").lower() in dict(Lead.SOURCE_CHOICES) else "other",
                status="new",
                priority="medium",
                estimated_value=est,
            )
            lead.score = lead.calculate_score()
            assign_lead_automatically(lead)
            lead.save()
            created_count += 1

        record_audit_log(
            action="import",
            resource_type="Lead",
            resource_name=f"Imported {created_count} leads",
            user=request.user,
            company=company,
            changes={"created": created_count, "skipped_duplicates": skipped_duplicates},
            request=request,
        )
        return Response({
            "created": created_count,
            "skipped_duplicates": skipped_duplicates,
            "errors": errors[:25],
        })


class LeadSourceViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = LeadSource.objects.all()
    serializer_class = LeadSourceSerializer
    permission_module = "leads"


class LeadAssignmentRuleViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = LeadAssignmentRule.objects.prefetch_related("assignees").all()
    serializer_class = LeadAssignmentRuleSerializer
    permission_module = "leads"
