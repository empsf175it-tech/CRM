from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.core.models import TenantModel
from apps.core.validators import validate_upload_file


class Task(TenantModel):
    TASK_TYPES = [
        ("task", "General Task"),
        ("follow_up", "Follow-Up"),
        ("call", "Call Reminder"),
        ("email", "Email Reminder"),
        ("meeting", "Meeting Prep"),
    ]
    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]
    STATUS_CHOICES = [
        ("todo", "To Do"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]
    RECURRENCE_CHOICES = [
        ("", "None"),
        ("daily", "Daily"),
        ("weekly", "Weekly"),
        ("monthly", "Monthly"),
    ]

    title = models.CharField(max_length=220, db_index=True)
    description = models.TextField(blank=True, default="")
    task_type = models.CharField(max_length=24, choices=TASK_TYPES, default="task")
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default="medium", db_index=True)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="todo", db_index=True)
    due_date = models.DateTimeField(null=True, blank=True, db_index=True)
    reminder_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    is_recurring = models.BooleanField(default=False)
    recurrence_rule = models.CharField(max_length=20, choices=RECURRENCE_CHOICES, blank=True, default="")
    overdue_notified = models.BooleanField(default=False)

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tasks",
        db_index=True,
    )
    lead = models.ForeignKey("leads.Lead", on_delete=models.SET_NULL, null=True, blank=True, related_name="tasks")
    customer = models.ForeignKey("customers.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="tasks")
    contact = models.ForeignKey("contacts.Contact", on_delete=models.SET_NULL, null=True, blank=True, related_name="tasks")
    deal = models.ForeignKey("deals.Deal", on_delete=models.SET_NULL, null=True, blank=True, related_name="tasks")

    class Meta:
        ordering = ["due_date", "-created_at"]
        indexes = [
            models.Index(fields=["company", "status", "due_date"]),
            models.Index(fields=["company", "assigned_to", "status"]),
        ]

    @property
    def is_overdue(self) -> bool:
        return bool(
            self.due_date
            and self.status in ("todo", "in_progress")
            and self.due_date < timezone.now()
        )

    def __str__(self):
        return self.title


class TaskComment(TenantModel):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    content = models.TextField()

    class Meta:
        ordering = ["created_at"]


class TaskAttachment(TenantModel):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="task_attachments/", validators=[validate_upload_file])
    file_name = models.CharField(max_length=255, blank=True, default="")
    file_size = models.PositiveBigIntegerField(default=0)

    def save(self, *args, **kwargs):
        if self.file and not self.file_name:
            self.file_name = self.file.name
        if self.file and not self.file_size:
            self.file_size = self.file.size
        super().save(*args, **kwargs)


class Activity(TenantModel):
    ACTIVITY_TYPES = [
        ("call", "Phone Call"),
        ("email", "Email"),
        ("meeting", "Meeting"),
        ("note", "Note"),
        ("task", "Task"),
        ("deal_update", "Deal Update"),
        ("status_change", "Status Change"),
        ("system", "System Event"),
    ]

    title = models.CharField(max_length=220)
    activity_type = models.CharField(max_length=24, choices=ACTIVITY_TYPES, default="note", db_index=True)
    description = models.TextField(blank=True, default="")
    duration_minutes = models.PositiveIntegerField(default=0)
    outcome = models.CharField(max_length=160, blank=True, default="")
    performed_at = models.DateTimeField(default=timezone.now, db_index=True)

    lead = models.ForeignKey("leads.Lead", on_delete=models.SET_NULL, null=True, blank=True, related_name="activities")
    customer = models.ForeignKey("customers.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="activities")
    contact = models.ForeignKey("contacts.Contact", on_delete=models.SET_NULL, null=True, blank=True, related_name="activities")
    deal = models.ForeignKey("deals.Deal", on_delete=models.SET_NULL, null=True, blank=True, related_name="activities")

    class Meta:
        verbose_name_plural = "Activities"
        ordering = ["-performed_at", "-created_at"]
