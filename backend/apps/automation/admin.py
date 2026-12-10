from django.contrib import admin
from apps.automation.models import (
    Automation,
    AutomationAction,
    AutomationExecutionLog,
    AutomationTrigger,
)

admin.site.register(Automation)
admin.site.register(AutomationTrigger)
admin.site.register(AutomationAction)
admin.site.register(AutomationExecutionLog)
