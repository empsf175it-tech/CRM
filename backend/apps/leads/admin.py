from django.contrib import admin
from apps.leads.models import Lead, LeadAssignmentRule, LeadNote, LeadSource

admin.site.register(Lead)
admin.site.register(LeadSource)
admin.site.register(LeadNote)
admin.site.register(LeadAssignmentRule)
