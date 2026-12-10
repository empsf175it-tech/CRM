from django.contrib import admin
from apps.core.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "company", "user", "action", "resource_type", "resource_name", "ip_address")
    list_filter = ("action", "resource_type", "company")
    search_fields = ("resource_name", "resource_id", "user__email")
    readonly_fields = [f.name for f in AuditLog._meta.fields]
