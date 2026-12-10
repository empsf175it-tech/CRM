from datetime import timedelta
from celery import shared_task
from django.utils import timezone


@shared_task
def send_meeting_reminders():
    from apps.calendar.models import Meeting
    from apps.notifications.services import create_notification

    now = timezone.now()
    window = now + timedelta(minutes=30)
    upcoming = Meeting.objects.filter(
        status="scheduled",
        reminder_sent=False,
        start_time__gte=now,
        start_time__lte=window,
    ).select_related("organizer", "company").prefetch_related("attendees")

    count = 0
    for meeting in upcoming:
        recipients = list(meeting.attendees.all())
        if meeting.organizer and meeting.organizer not in recipients:
            recipients.append(meeting.organizer)
        for user in recipients:
            create_notification(
                company=meeting.company,
                recipient=user,
                category="meeting",
                title=f"Upcoming Meeting: {meeting.title}",
                message=f"Starts at {meeting.start_time.strftime('%H:%M')} ({meeting.location or meeting.meeting_link or 'TBD'}).",
                link="/app/#calendar",
            )
        meeting.reminder_sent = True
        meeting.save(update_fields=["reminder_sent"])
        count += 1
    return {"reminders_sent": count}
