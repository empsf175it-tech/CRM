from django.db import transaction
from rest_framework import serializers
from apps.finance.models import Invoice, InvoiceItem, Payment, TaxRate


class TaxRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxRate
        fields = ["id", "name", "rate", "description", "is_default", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]


class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = ["id", "description", "quantity", "unit_price", "tax_rate", "line_total"]
        read_only_fields = ["id", "line_total"]


class InvoiceSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    deal_title = serializers.CharField(source="deal.title", read_only=True, default="")
    balance_due = serializers.ReadOnlyField()
    items = InvoiceItemSerializer(many=True, required=False)

    class Meta:
        model = Invoice
        fields = [
            "id", "invoice_number", "customer", "customer_name", "deal", "deal_title",
            "status", "issue_date", "due_date", "currency", "subtotal", "tax_rate",
            "tax_amount", "discount_amount", "total_amount", "amount_paid", "balance_due",
            "notes", "terms", "items", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "invoice_number", "subtotal", "tax_amount", "total_amount",
            "amount_paid", "balance_due", "created_at", "updated_at",
        ]

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop("items", [])
        invoice = Invoice.objects.create(**validated_data)
        for item_data in items_data:
            InvoiceItem.objects.create(invoice=invoice, **item_data)
        invoice.recalculate_totals()
        return invoice

    @transaction.atomic
    def update(self, instance, validated_data):
        items_data = validated_data.pop("items", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if items_data is not None:
            instance.items.all().delete()
            for item_data in items_data:
                InvoiceItem.objects.create(invoice=instance, **item_data)
        instance.recalculate_totals()
        return instance


class PaymentSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "invoice", "invoice_number", "customer", "customer_name",
            "amount", "currency", "payment_method", "status", "payment_date",
            "transaction_reference", "gateway_payment_id", "notes", "created_at",
        ]
        read_only_fields = ["id", "customer", "created_at"]
