from django.contrib import admin
from apps.companies.models import Company, Branch, Department, Team

admin.site.register(Company)
admin.site.register(Branch)
admin.site.register(Department)
admin.site.register(Team)
