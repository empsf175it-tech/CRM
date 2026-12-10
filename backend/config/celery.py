import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("meridian_crm")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "check-overdue-tasks-every-hour": {
        "task": "apps.tasks.tasks.check_overdue_tasks",
        "schedule": crontab(minute=0),
    },
    "check-overdue-invoices-daily": {
        "task": "apps.finance.tasks.check_overdue_invoices",
        "schedule": crontab(hour=8, minute=0),
    },
    "send-upcoming-meeting-reminders": {
        "task": "apps.calendar.tasks.send_meeting_reminders",
        "schedule": crontab(minute="*/15"),
    },
    "flag-inactive-leads-daily": {
        "task": "apps.leads.tasks.flag_inactive_leads",
        "schedule": crontab(hour=7, minute=30),
    },
}
