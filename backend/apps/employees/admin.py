from django.contrib import admin
from apps.employees.models import AttendanceRecord, EmployeeProfile

admin.site.register(EmployeeProfile)
admin.site.register(AttendanceRecord)
