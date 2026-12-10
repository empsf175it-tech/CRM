from django.contrib import admin
from apps.integrations.models import (
    APIKey,
    CustomField,
    CustomFieldValue,
    CustomModule,
    CustomModuleRecord,
    IntegrationConfiguration,
)

admin.site.register(IntegrationConfiguration)
admin.site.register(APIKey)
admin.site.register(CustomField)
admin.site.register(CustomFieldValue)
admin.site.register(CustomModule)
admin.site.register(CustomModuleRecord)
