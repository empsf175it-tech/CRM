from django.contrib import admin
from apps.calendar.models import CalendarEvent, Meeting

admin.site.register(CalendarEvent)
admin.site.register(Meeting)
