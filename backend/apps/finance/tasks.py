from celery import shared_task
from django.utils import timezone


@shared_task
def check_overdue_invoices():
    from apps.automation.engine import trigger_automations
    from apps.finance.models import Invoice

    today = timezone.localdate()
    overdue_qs = Invoice.objects.filter(
        status__in=["sent", "partially_paid"],
        due_date__lt=today,
    )
    count = 0
    for inv in overdue_qs:
        inv.status = "overdue"
        inv.save(update_fields=["status", "updated_at"])
        if not inv.overdue_notified:
            inv.overdue_notified = True
            inv.save(update_fields=["overdue_notified"])
            trigger_automations("invoice_overdue", inv)
        count += 1
    return {"marked_overdue": count}
