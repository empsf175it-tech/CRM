from datetime import timedelta
from celery import shared_task
from django.db.models import Q
from django.utils import timezone


@shared_task
def flag_inactive_leads(inactive_days: int = 14):
    from apps.leads.models import Lead

    cutoff = timezone.now() - timedelta(days=inactive_days)
    updated = Lead.objects.filter(
        status__in=["new", "contacted", "qualified"],
        is_inactive=False,
    ).filter(
        Q(last_activity_at__lt=cutoff) | Q(last_activity_at__isnull=True, created_at__lt=cutoff)
    ).update(is_inactive=True)
    return {"flagged_inactive_leads": updated}
