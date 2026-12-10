from celery import shared_task
from django.utils import timezone


@shared_task
def check_overdue_tasks():
    from apps.notifications.services import create_notification
    from apps.tasks.models import Task

    now = timezone.now()
    overdue = Task.objects.filter(
        status__in=["todo", "in_progress"],
        due_date__lt=now,
        overdue_notified=False,
    ).select_related("assigned_to", "company")

    count = 0
    for task in overdue:
        if task.assigned_to_id:
            create_notification(
                company=task.company,
                recipient=task.assigned_to,
                category="task",
                title=f"Overdue Task: {task.title}",
                message=f"Task '{task.title}' passed its deadline ({task.due_date.strftime('%Y-%m-%d %H:%M')}).",
                link=f"/app/#tasks",
            )
        task.overdue_notified = True
        task.save(update_fields=["overdue_notified"])
        count += 1
    return {"notified_overdue_tasks": count}
