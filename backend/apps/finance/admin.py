from django.contrib import admin
from apps.finance.models import Invoice, InvoiceItem, Payment, TaxRate

admin.site.register(TaxRate)
admin.site.register(Invoice)
admin.site.register(InvoiceItem)
admin.site.register(Payment)
