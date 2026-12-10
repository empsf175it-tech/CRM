from django.contrib import admin
from apps.customers.models import (
    Customer,
    CustomerCategory,
    CustomerNote,
    CustomerRelationship,
    CustomerSegment,
)

admin.site.register(Customer)
admin.site.register(CustomerCategory)
admin.site.register(CustomerSegment)
admin.site.register(CustomerNote)
admin.site.register(CustomerRelationship)
