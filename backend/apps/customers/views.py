import csv
from django.db.models import Avg, Count, Sum
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.audit import record_audit_log
from apps.core.mixins import TenantScopedMixin
from apps.customers.models import (
    Customer,
    CustomerCategory,
    CustomerNote,
    CustomerRelationship,
    CustomerSegment,
)
from apps.customers.serializers import (
    CustomerCategorySerializer,
    CustomerNoteSerializer,
    CustomerRelationshipSerializer,
    CustomerSegmentSerializer,
    CustomerSerializer,
)


class CustomerViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Customer.objects.select_related(
        "category", "segment", "assigned_to", "parent_customer", "branch"
    ).all()
    serializer_class = CustomerSerializer
    permission_module = "customers"
    action_permission_map = {"export_data": "export"}
    filterset_fields = ["customer_type", "status", "churn_risk", "journey_stage", "category", "segment", "assigned_to", "industry"]
    search_fields = ["name", "email", "phone", "industry", "city", "country"]
    ordering_fields = ["name", "lifetime_value", "health_score", "created_at", "last_interaction_at"]

    def perform_create(self, serializer):
        customer = super().perform_create(serializer)
        from apps.automation.engine import trigger_automations
        from apps.notifications.services import create_notification

        if customer.assigned_to_id:
            create_notification(
                company=customer.company,
                recipient=customer.assigned_to,
                category="customer",
                title="New Customer Added",
                message=f"Customer {customer.name} has been added and assigned to you.",
                link=f"/app/#customers/{customer.id}",
            )
        trigger_automations("customer_created", customer, user=self.request.user)

    @action(detail=True, methods=["get"])
    def profile(self, request, pk=None):
        """Full 360-degree customer profile with contacts, deals, invoices, tickets, docs, communications, and timeline."""
        customer = self.get_object()
        customer.recalculate_health_and_ltv()

        from apps.communications.serializers import CommunicationLogSerializer
        from apps.contacts.serializers import ContactSerializer
        from apps.deals.serializers import DealSerializer
        from apps.documents.serializers import DocumentSerializer
        from apps.finance.serializers import InvoiceSerializer
        from apps.support.serializers import SupportTicketSerializer

        contacts = customer.contacts.filter(is_deleted=False)[:50]
        deals = customer.deals.filter(is_deleted=False).select_related("stage", "pipeline", "assigned_to")[:50]
        invoices = customer.invoices.filter(is_deleted=False)[:50]
        tickets = customer.tickets.filter(is_deleted=False)[:50]
        documents = customer.documents.filter(is_deleted=False)[:50]
        communications = customer.communication_logs.filter(is_deleted=False)[:50]
        notes = customer.note_entries.select_related("created_by").all()[:30]
        relationships = CustomerRelationship.objects.filter(
            company=customer.company, from_customer=customer
        ).select_related("from_customer", "to_customer")

        return Response({
            "customer": CustomerSerializer(customer).data,
            "contacts": ContactSerializer(contacts, many=True).data,
            "deals": DealSerializer(deals, many=True).data,
            "invoices": InvoiceSerializer(invoices, many=True).data,
            "tickets": SupportTicketSerializer(tickets, many=True).data,
            "documents": DocumentSerializer(documents, many=True).data,
            "communications": CommunicationLogSerializer(communications, many=True).data,
            "notes": CustomerNoteSerializer(notes, many=True).data,
            "relationships": CustomerRelationshipSerializer(relationships, many=True).data,
        })

    @action(detail=True, methods=["get", "post"])
    def notes(self, request, pk=None):
        customer = self.get_object()
        if request.method == "POST":
            serializer = CustomerNoteSerializer(data={**request.data, "customer": str(customer.id)})
            serializer.is_valid(raise_exception=True)
            note = serializer.save(
                company=customer.company,
                branch=customer.branch,
                created_by=request.user,
                updated_by=request.user,
            )
            return Response(CustomerNoteSerializer(note).data, status=status.HTTP_201_CREATED)
        return Response(CustomerNoteSerializer(customer.note_entries.all(), many=True).data)

    @action(detail=False, methods=["get"])
    def analytics(self, request):
        qs = self.get_queryset()
        total = qs.count()
        total_ltv = qs.aggregate(s=Sum("lifetime_value"))["s"] or 0
        avg_health = qs.aggregate(a=Avg("health_score"))["a"] or 0
        by_churn = list(qs.values("churn_risk").annotate(count=Count("id")))
        by_journey = list(qs.values("journey_stage").annotate(count=Count("id"), ltv=Sum("lifetime_value")))
        by_status = list(qs.values("status").annotate(count=Count("id")))
        return Response({
            "total_customers": total,
            "total_lifetime_value": float(total_ltv),
            "average_health_score": round(float(avg_health), 1),
            "at_risk_count": qs.filter(churn_risk__in=["high", "critical"]).count(),
            "by_churn_risk": by_churn,
            "by_journey_stage": by_journey,
            "by_status": by_status,
        })

    @action(detail=False, methods=["get"], url_path="export")
    def export_data(self, request):
        qs = self.filter_queryset(self.get_queryset())
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="meridian_customers.csv"'
        writer = csv.writer(resp)
        writer.writerow(["Name", "Type", "Email", "Phone", "Industry", "Status", "Journey Stage", "Health Score", "Churn Risk", "LTV"])
        for c in qs:
            writer.writerow([
                c.name, c.customer_type, c.email, c.phone, c.industry,
                c.status, c.journey_stage, c.health_score, c.churn_risk, float(c.lifetime_value),
            ])
        record_audit_log(
            action="export",
            resource_type="Customer",
            resource_name=f"Exported {qs.count()} customers",
            user=request.user,
            company=self.get_active_company(),
            request=request,
        )
        return resp


class CustomerCategoryViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = CustomerCategory.objects.all()
    serializer_class = CustomerCategorySerializer
    permission_module = "customers"


class CustomerSegmentViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = CustomerSegment.objects.all()
    serializer_class = CustomerSegmentSerializer
    permission_module = "customers"


class CustomerRelationshipViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = CustomerRelationship.objects.select_related("from_customer", "to_customer").all()
    serializer_class = CustomerRelationshipSerializer
    permission_module = "customers"
