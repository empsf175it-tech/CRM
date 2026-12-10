from django.conf import settings
from django.db import models
from apps.core.models import TenantModel


class CalendarEvent(TenantModel):
    EVENT_TYPES = [
        ("meeting", "Meeting"),
        ("appointment", "Customer Appointment"),
        ("call", "Scheduled Call"),
        ("deadline", "Deadline"),
        ("reminder", "Reminder"),
        ("other", "Other"),
    ]
    RECURRENCE_CHOICES = [
        ("", "None"),
        ("daily", "Daily"),
        ("weekly", "Weekly"),
        ("monthly", "Monthly"),
    ]

    title = models.CharField(max_length=220, db_index=True)
    description = models.TextField(blank=True, default="")
    event_type = models.CharField(max_length=24, choices=EVENT_TYPES, default="meeting", db_index=True)
    start_time = models.DateTimeField(db_index=True)
    end_time = models.DateTimeField(db_index=True)
    all_day = models.BooleanField(default=False)
    location = models.CharField(max_length=255, blank=True, default="")
    color = models.CharField(max_length=24, default="#6366f1")
    is_recurring = models.BooleanField(default=False)
    recurrence_rule = models.CharField(max_length=20, choices=RECURRENCE_CHOICES, blank=True, default="")
    reminder_minutes = models.PositiveIntegerField(default=15)

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="calendar_events",
    )
    attendees = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="attending_events"
    )
    lead = models.ForeignKey("leads.Lead", on_delete=models.SET_NULL, null=True, blank=True, related_name="calendar_events")
    customer = models.ForeignKey("customers.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="calendar_events")
    deal = models.ForeignKey("deals.Deal", on_delete=models.SET_NULL, null=True, blank=True, related_name="calendar_events")
    external_google_id = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["start_time"]
        indexes = [
            models.Index(fields=["company", "start_time", "end_time"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.start_time})"


class Meeting(TenantModel):
    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
        ("no_show", "No Show"),
    ]

    title = models.CharField(max_length=220, db_index=True)
    agenda = models.TextField(blank=True, default="")
    meeting_notes = models.TextField(blank=True, default="")
    start_time = models.DateTimeField(db_index=True)
    end_time = models.DateTimeField(db_index=True)
    location = models.CharField(max_length=255, blank=True, default="")
    meeting_link = models.URLField(blank=True, default="")
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="scheduled", db_index=True)
    reminder_sent = models.BooleanField(default=False)

    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="organized_meetings",
    )
    attendees = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="meetings"
    )
    lead = models.ForeignKey("leads.Lead", on_delete=models.SET_NULL, null=True, blank=True, related_name="meetings")
    customer = models.ForeignKey("customers.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="meetings")
    contact = models.ForeignKey("contacts.Contact", on_delete=models.SET_NULL, null=True, blank=True, related_name="meetings")
    deal = models.ForeignKey("deals.Deal", on_delete=models.SET_NULL, null=True, blank=True, related_name="meetings")
    calendar_event = models.OneToOneField(
        CalendarEvent, on_delete=models.SET_NULL, null=True, blank=True, related_name="meeting_detail"
    )

    class Meta:
        ordering = ["start_time"]

    def __str__(self):
        return self.title
