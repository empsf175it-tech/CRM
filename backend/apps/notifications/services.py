import logging
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.mail import send_mail

from apps.notifications.models import Notification

logger = logging.getLogger(__name__)


def create_notification(
    *,
    company,
    recipient,
    title: str,
    message: str,
    category: str = "system",
    priority: str = "normal",
    link: str = "",
    metadata: dict = None,
    send_email: bool = False,
):
    if not recipient or not company:
        return None

    notif = Notification.objects.create(
        company=company,
        branch=getattr(recipient, "branch", None),
        recipient=recipient,
        category=category,
        priority=priority,
        title=title[:200],
        message=message,
        link=link,
        metadata=metadata or {},
    )

    # Push live over WebSockets via Channels
    try:
        channel_layer = get_channel_layer()
        if channel_layer:
            async_to_sync(channel_layer.group_send)(
                f"notifications_{recipient.id}",
                {
                    "type": "notification_event",
                    "payload": {
                        "id": str(notif.id),
                        "category": notif.category,
                        "priority": notif.priority,
                        "title": notif.title,
                        "message": notif.message,
                        "link": notif.link,
                        "is_read": False,
                        "created_at": notif.created_at.isoformat(),
                    },
                },
            )
    except Exception as exc:
        logger.debug("Channel layer notification broadcast skipped: %s", exc)

    # Optional email alert respecting user preference
    if send_email:
        prefs = getattr(getattr(recipient, "preferences", None), "notification_settings", {}) or {}
        if prefs.get("email_enabled", True):
            send_mail(
                subject=f"[Meridian CRM] {title}",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient.email],
                fail_silently=True,
            )

    return notif
