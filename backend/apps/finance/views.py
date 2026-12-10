import os
from decimal import Decimal
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.audit import record_audit_log
from apps.core.mixins import TenantScopedMixin
from apps.finance.models import Invoice, Payment, TaxRate
from apps.finance.pdf import generate_invoice_pdf
from apps.finance.serializers import InvoiceSerializer, PaymentSerializer, TaxRateSerializer


class TaxRateViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = TaxRate.objects.all()
    serializer_class = TaxRateSerializer
    permission_module = "invoices"


class InvoiceViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Invoice.objects.select_related("customer", "deal", "company").prefetch_related("items", "payments").all()
    serializer_class = InvoiceSerializer
    permission_module = "invoices"
    audit_resource_name_field = "invoice_number"
    action_permission_map = {"download_pdf": "export"}
    filterset_fields = ["status", "customer", "deal", "currency"]
    search_fields = ["invoice_number", "customer__name", "notes"]
    ordering_fields = ["issue_date", "due_date", "total_amount", "created_at"]

    @action(detail=True, methods=["get"], url_path="pdf")
    def download_pdf(self, request, pk=None):
        invoice = self.get_object()
        pdf_bytes = generate_invoice_pdf(invoice)
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{invoice.invoice_number}.pdf"'
        return resp

    @action(detail=True, methods=["post"], url_path="initiate-gateway")
    def initiate_gateway(self, request, pk=None):
        """
        Payment gateway architecture for Stripe and Razorpay.
        Never stores card details; checks real company/env credentials and reports honestly if unconfigured.
        """
        invoice = self.get_object()
        gateway = (request.data.get("gateway") or "stripe").lower()
        if invoice.balance_due <= Decimal("0.00"):
            return Response({"detail": "Invoice has no remaining balance."}, status=400)

        from apps.integrations.models import IntegrationConfiguration

        if gateway == "stripe":
            cfg = IntegrationConfiguration.objects.filter(
                company=invoice.company, provider="stripe", is_active=True
            ).first()
            secret = cfg.get_secret("secret_key") if cfg else os.getenv("STRIPE_SECRET_KEY", "")
            if not secret:
                return Response(
                    {
                        "configured": False,
                        "gateway": "stripe",
                        "detail": "Stripe is not configured. Add STRIPE_SECRET_KEY in Integration Settings or environment variables.",
                    },
                    status=400,
                )
            return Response({
                "configured": True,
                "gateway": "stripe",
                "amount": float(invoice.balance_due),
                "currency": invoice.currency,
                "invoice_number": invoice.invoice_number,
                "detail": "Stripe gateway credentials detected. Ready to create Checkout Session via Stripe API.",
            })

        elif gateway == "razorpay":
            cfg = IntegrationConfiguration.objects.filter(
                company=invoice.company, provider="razorpay", is_active=True
            ).first()
            key_id = cfg.config_json.get("key_id") if cfg else os.getenv("RAZORPAY_KEY_ID", "")
            key_secret = cfg.get_secret("key_secret") if cfg else os.getenv("RAZORPAY_KEY_SECRET", "")
            if not key_id or not key_secret:
                return Response(
                    {
                        "configured": False,
                        "gateway": "razorpay",
                        "detail": "Razorpay is not configured. Add RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET in Integration Settings or environment variables.",
                    },
                    status=400,
                )
            return Response({
                "configured": True,
                "gateway": "razorpay",
                "amount": float(invoice.balance_due),
                "currency": invoice.currency,
                "invoice_number": invoice.invoice_number,
                "detail": "Razorpay gateway credentials detected. Ready to create Order via Razorpay API.",
            })

        return Response({"detail": "Unsupported gateway. Use 'stripe' or 'razorpay'."}, status=400)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        qs = self.get_queryset()
        total_invoiced = qs.exclude(status="cancelled").aggregate(s=Sum("total_amount"))["s"] or Decimal("0.00")
        total_collected = qs.exclude(status="cancelled").aggregate(s=Sum("amount_paid"))["s"] or Decimal("0.00")
        overdue_total = qs.filter(status="overdue").aggregate(s=Sum("total_amount"))["s"] or Decimal("0.00")
        pending_balance = max(Decimal("0.00"), total_invoiced - total_collected)
        by_status = list(qs.values("status").annotate(count=Count("id"), total=Sum("total_amount")))
        for row in by_status:
            row["total"] = float(row["total"] or 0)

        return Response({
            "total_invoices": qs.count(),
            "total_invoiced": float(total_invoiced),
            "total_collected": float(total_collected),
            "pending_balance": float(pending_balance),
            "overdue_total": float(overdue_total),
            "overdue_count": qs.filter(status="overdue").count(),
            "by_status": by_status,
        })


class PaymentViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Payment.objects.select_related("invoice", "customer").all()
    serializer_class = PaymentSerializer
    permission_module = "payments"
    audit_resource_name_field = "transaction_reference"
    filterset_fields = ["status", "payment_method", "invoice", "customer"]
    search_fields = ["transaction_reference", "invoice__invoice_number", "customer__name"]
    ordering_fields = ["payment_date", "amount", "created_at"]

    @transaction.atomic
    def perform_create(self, serializer):
        invoice = serializer.validated_data["invoice"]
        if invoice.company_id != self.get_active_company().id:
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Invoice does not belong to your company.")
        payment = serializer.save(
            company=invoice.company,
            branch=invoice.branch or self.request.user.branch,
            customer=invoice.customer,
            currency=serializer.validated_data.get("currency") or invoice.currency,
            created_by=self.request.user,
            updated_by=self.request.user,
        )
        invoice.recalculate_totals()

        record_audit_log(
            action="payment",
            resource_type="Payment",
            resource_id=payment.id,
            resource_name=f"{payment.amount} {payment.currency} for {invoice.invoice_number}",
            user=self.request.user,
            company=invoice.company,
            request=self.request,
        )

        if payment.status == "completed":
            from apps.automation.engine import trigger_automations
            from apps.notifications.services import create_notification

            if invoice.created_by_id:
                create_notification(
                    company=invoice.company,
                    recipient=invoice.created_by,
                    category="payment",
                    title=f"Payment Received — {invoice.invoice_number}",
                    message=f"{payment.currency} {payment.amount:,.2f} recorded from {invoice.customer.name}.",
                    link="/app/#finance",
                )
            trigger_automations("payment_received", payment, user=self.request.user)

    @transaction.atomic
    def perform_update(self, serializer):
        payment = super().perform_update(serializer)
        payment.invoice.recalculate_totals()

    @transaction.atomic
    def perform_destroy(self, instance):
        invoice = instance.invoice
        super().perform_destroy(instance)
        invoice.recalculate_totals()
