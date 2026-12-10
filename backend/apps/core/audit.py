from apps.core.models import AuditLog


def get_client_ip(request):
    if not request:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record_audit_log(
    *,
    action: str,
    resource_type: str,
    resource_id: str = "",
    resource_name: str = "",
    user=None,
    company=None,
    changes: dict = None,
    request=None,
):
    if company is None and user is not None:
        company = getattr(user, "company", None)
    return AuditLog.objects.create(
        company=company,
        user=user if (user and getattr(user, "is_authenticated", False)) else None,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else "",
        resource_name=(resource_name or "")[:255],
        changes=changes or {},
        ip_address=get_client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:512] if request else ""),
    )
