from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils import timezone
from apps.core.models import TenantModel


class TaxRate(TenantModel):
    name = models.CharField(max_length=100)
    rate = models.DecimalField(
        max_digits=5, decimal_places=2, validators=[MinValueValidator(Decimal("0.00"))]
    )
    description = models.CharField(max_length=255, blank=True, default="")
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-is_default", "name"]

    def __str__(self):
        return f"{self.name} ({self.rate}%)"


class Invoice(TenantModel):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("sent", "Sent"),
        ("partially_paid", "Partially Paid"),
        ("paid", "Paid"),
        ("overdue", "Overdue"),
        ("cancelled", "Cancelled"),
    ]

    invoice_number = models.CharField(max_length=50, db_index=True, blank=True)
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.CASCADE, related_name="invoices", db_index=True
    )
    deal = models.ForeignKey(
        "deals.Deal", on_delete=models.SET_NULL, null=True, blank=True, related_name="invoices"
    )
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="draft", db_index=True)
    issue_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(db_index=True)
    currency = models.CharField(max_length=10, default="USD")

    subtotal = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0.00"))
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0.00"))
    amount_paid = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0.00"))

    notes = models.TextField(blank=True, default="")
    terms = models.TextField(blank=True, default="Payment due within 30 days.")
    overdue_notified = models.BooleanField(default=False)

    class Meta:
        ordering = ["-issue_date", "-created_at"]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "invoice_number"]),
        ]

    @property
    def balance_due(self) -> Decimal:
        bal = (self.total_amount - self.amount_paid).quantize(Decimal("0.01"))
        return max(Decimal("0.00"), bal)

    def save(self, *args, **kwargs):
        if not self.invoice_number and self.company_id:
            prefix = self.company.invoice_prefix or "INV"
            cnt = Invoice.all_objects.filter(company_id=self.company_id).count() + 1
            self.invoice_number = f"{prefix}-{timezone.localdate().year}-{cnt:05d}"
        super().save(*args, **kwargs)

    @transaction.atomic
    def recalculate_totals(self):
        items = self.items.all()
        subtotal = Decimal("0.00")
        item_tax_total = Decimal("0.00")
        for item in items:
            line_sub = (item.quantity * item.unit_price).quantize(Decimal("0.01"))
            subtotal += line_sub
            if item.tax_rate > 0:
                item_tax_total += (line_sub * item.tax_rate / Decimal("100")).quantize(Decimal("0.01"))

        if item_tax_total > 0:
            tax_amount = item_tax_total
        else:
            taxable = max(Decimal("0.00"), subtotal - self.discount_amount)
            tax_amount = (taxable * self.tax_rate / Decimal("100")).quantize(Decimal("0.01"))

        total = max(Decimal("0.00"), subtotal - self.discount_amount + tax_amount).quantize(Decimal("0.01"))

        paid = (
            self.payments.filter(is_deleted=False, status="completed")
            .aggregate(s=models.Sum("amount"))["s"]
            or Decimal("0.00")
        )

        self.subtotal = subtotal
        self.tax_amount = tax_amount
        self.total_amount = total
        self.amount_paid = paid

        if self.status != "cancelled":
            if total > 0 and paid >= total:
                self.status = "paid"
            elif paid > 0:
                self.status = "partially_paid"
            elif self.status in ("paid", "partially_paid"):
                self.status = "sent"

        self.save(
            update_fields=[
                "subtotal", "tax_amount", "total_amount", "amount_paid", "status", "updated_at",
            ]
        )
        if self.customer_id:
            self.customer.recalculate_health_and_ltv()

    def __str__(self):
        return f"{self.invoice_number} — {self.customer.name}"


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("1.00"), validators=[MinValueValidator(Decimal("0.01"))]
    )
    unit_price = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0.00"))]
    )
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    line_total = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0.00"))

    def save(self, *args, **kwargs):
        self.line_total = (self.quantity * self.unit_price).quantize(Decimal("0.01"))
        super().save(*args, **kwargs)


class Payment(TenantModel):
    METHOD_CHOICES = [
        ("bank_transfer", "Bank Transfer"),
        ("stripe", "Stripe"),
        ("razorpay", "Razorpay"),
        ("cash", "Cash"),
        ("check", "Check"),
        ("wire", "Wire Transfer"),
        ("other", "Other"),
    ]
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("refunded", "Refunded"),
    ]

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="payments", db_index=True)
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.CASCADE, related_name="payments", db_index=True
    )
    amount = models.DecimalField(
        max_digits=16, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    currency = models.CharField(max_length=10, default="USD")
    payment_method = models.CharField(max_length=24, choices=METHOD_CHOICES, default="bank_transfer")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="completed", db_index=True)
    payment_date = models.DateField(default=timezone.localdate, db_index=True)
    transaction_reference = models.CharField(max_length=160, blank=True, default="")
    gateway_payment_id = models.CharField(max_length=160, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-payment_date", "-created_at"]

    def __str__(self):
        return f"Payment {self.amount} {self.currency} ({self.invoice.invoice_number})"
