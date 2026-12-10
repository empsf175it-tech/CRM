import hashlib
import logging
import threading
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from apps.automation.models import (
    Automation,
    AutomationExecutionLog,
    AutomationTrigger,
)

logger = logging.getLogger(__name__)

# Thread-local guard preventing infinite recursive automation chains
_execution_context = threading.local()
MAX_AUTOMATION_DEPTH = 2


def _get_depth() -> int:
    return getattr(_execution_context, "depth", 0)


def _evaluate_condition(cond: dict, instance, extra: dict) -> bool:
    field = cond.get("field", "")
    operator = cond.get("operator", "equals")
    expected = cond.get("value")

    if not field:
        return True

    # Resolve attribute value safely
    actual = extra.get(field) if field in extra else None
    if actual is None:
        if field == "lead_source":
            actual = getattr(instance, "source", None)
        elif field == "lead_score":
            actual = getattr(instance, "score", None)
        elif field == "deal_value":
            actual = getattr(instance, "value", None)
        elif field == "customer_category":
            cat = getattr(instance, "category", None)
            actual = cat.name if cat else ""
        elif field == "employee_assignment":
            actual = str(getattr(instance, "assigned_to_id", "") or "")
        elif field == "task_status":
            actual = getattr(instance, "status", None)
        elif field == "payment_status":
            actual = getattr(instance, "status", None)
        else:
            actual = getattr(instance, field, None)

    if actual is None:
        return False

    try:
        if operator in ("gt", "gte", "lt", "lte"):
            a_num = float(actual)
            e_num = float(expected)
            if operator == "gt":
                return a_num > e_num
            if operator == "gte":
                return a_num >= e_num
            if operator == "lt":
                return a_num < e_num
            if operator == "lte":
                return a_num <= e_num
        a_str = str(actual).strip().lower()
        e_str = str(expected).strip().lower()
        if operator == "equals":
            return a_str == e_str
        if operator == "not_equals":
            return a_str != e_str
        if operator == "contains":
            return e_str in a_str
    except (TypeError, ValueError):
        return False
    return True


def _resolve_resource(resource_type: str, resource_id: str, company_id):
    from apps.customers.models import Customer
    from apps.deals.models import Deal
    from apps.finance.models import Invoice, Payment
    from apps.leads.models import Lead
    from apps.support.models import SupportTicket
    from apps.tasks.models import Task

    mapping = {
        "Lead": Lead,
        "Customer": Customer,
        "Deal": Deal,
        "Task": Task,
        "Invoice": Invoice,
        "Payment": Payment,
        "SupportTicket": SupportTicket,
    }
    model_cls = mapping.get(resource_type)
    if not model_cls:
        return None
    return model_cls.objects.filter(id=resource_id, company_id=company_id).first()


def _execute_action(action, instance, company):
    from apps.accounts.models import User
    from apps.deals.models import PipelineStage
    from apps.leads.services import assign_lead_automatically
    from apps.notifications.services import create_notification
    from apps.tasks.models import Task

    cfg = action.config or {}
    atype = action.action_type

    if atype == "assign_lead" and instance.__class__.__name__ == "Lead":
        target_uid = cfg.get("user_id")
        if target_uid:
            user = User.objects.filter(id=target_uid, company=company, is_active=True).first()
            if user:
                instance.assigned_to = user
                instance.save(update_fields=["assigned_to", "updated_at"])
                return f"Assigned lead to {user.full_name}"
        assigned = assign_lead_automatically(instance)
        if assigned:
            instance.save(update_fields=["assigned_to", "updated_at"])
            return f"Auto-assigned lead to {assigned.full_name}"
        return "No eligible sales rep found"

    elif atype == "assign_employee":
        target_uid = cfg.get("user_id")
        user = User.objects.filter(id=target_uid, company=company, is_active=True).first() if target_uid else None
        if user and hasattr(instance, "assigned_to"):
            instance.assigned_to = user
            instance.save(update_fields=["assigned_to", "updated_at"])
            return f"Assigned to {user.full_name}"
        return "No valid employee specified"

    elif atype in ("create_task", "create_follow_up"):
        due_days = int(cfg.get("due_in_days", 2))
        assignee = None
        if cfg.get("user_id"):
            assignee = User.objects.filter(id=cfg["user_id"], company=company).first()
        if not assignee:
            assignee = getattr(instance, "assigned_to", None) or getattr(instance, "created_by", None)

        title = cfg.get("title") or (
            f"Follow up: {instance}" if atype == "create_follow_up" else f"Action required: {instance}"
        )
        kwargs = {
            "company": company,
            "branch": getattr(instance, "branch", None),
            "title": title[:220],
            "description": cfg.get("description", f"Auto-created by workflow '{action.automation.name}'."),
            "task_type": "follow_up" if atype == "create_follow_up" else "task",
            "priority": cfg.get("priority", "high"),
            "status": "todo",
            "due_date": timezone.now() + timedelta(days=due_days),
            "assigned_to": assignee,
        }
        rname = instance.__class__.__name__
        if rname == "Lead":
            kwargs["lead"] = instance
        elif rname == "Customer":
            kwargs["customer"] = instance
        elif rname == "Deal":
            kwargs["deal"] = instance
            kwargs["customer"] = instance.customer
        task = Task.objects.create(**kwargs)
        return f"Created task '{task.title}'"

    elif atype == "send_notification":
        recipient = None
        if cfg.get("user_id"):
            recipient = User.objects.filter(id=cfg["user_id"], company=company).first()
        if not recipient:
            recipient = getattr(instance, "assigned_to", None) or getattr(instance, "created_by", None)
        if not recipient:
            recipient = User.objects.filter(company=company, role_slug="company_admin", is_active=True).first()
        if recipient:
            create_notification(
                company=company,
                recipient=recipient,
                category="automation",
                priority=cfg.get("priority", "normal"),
                title=cfg.get("title") or f"Workflow Alert: {action.automation.name}",
                message=cfg.get("message") or f"Triggered by {instance.__class__.__name__}: {instance}",
                link=cfg.get("link", "/app/#automation"),
            )
            return f"Notification sent to {recipient.email}"
        return "No recipient available"

    elif atype == "send_email":
        to_email = cfg.get("to_email") or getattr(instance, "email", "")
        if not to_email and getattr(instance, "customer", None):
            to_email = instance.customer.email
        if not to_email:
            return "Skipped email: no recipient email address"
        subject = cfg.get("subject") or f"Update from {company.name}"
        body = cfg.get("body") or f"Hello,\n\nThis is an automated update regarding {instance}."
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[to_email],
            fail_silently=False,
        )
        return f"Email sent to {to_email}"

    elif atype == "update_lead_status" and instance.__class__.__name__ == "Lead":
        new_status = cfg.get("status", "contacted")
        instance.status = new_status
        instance.save(update_fields=["status", "updated_at"])
        return f"Lead status updated to {new_status}"

    elif atype == "update_deal_stage" and instance.__class__.__name__ == "Deal":
        stage_id = cfg.get("stage_id")
        stage = PipelineStage.objects.filter(id=stage_id, company=company).first() if stage_id else None
        if stage:
            instance.stage = stage
            instance.probability = stage.probability
            instance.save(update_fields=["stage", "probability", "updated_at"])
            return f"Deal moved to stage '{stage.name}'"
        return "Target stage not found"

    return f"Action '{atype}' completed (no-op for {instance.__class__.__name__})"


def run_automation_log(log_id: str, extra: dict = None):
    extra = extra or {}
    log = AutomationExecutionLog.objects.select_related("automation", "company").filter(id=log_id).first()
    if not log:
        return

    automation = log.automation
    if not automation.is_active:
        log.status = "skipped"
        log.error_message = "Automation is paused."
        log.save(update_fields=["status", "error_message"])
        return

    depth = _get_depth()
    if depth >= MAX_AUTOMATION_DEPTH:
        log.status = "skipped"
        log.error_message = "Prevented potential infinite automation loop (max depth reached)."
        log.save(update_fields=["status", "error_message"])
        return

    _execution_context.depth = depth + 1
    log.status = "running"
    log.started_at = timezone.now()
    log.save(update_fields=["status", "started_at"])

    try:
        instance = _resolve_resource(log.resource_type, log.resource_id, log.company_id)
        if not instance:
            raise ValueError(f"Target resource {log.resource_type}({log.resource_id}) not found.")

        # Evaluate conditions
        for cond in automation.conditions or []:
            if not _evaluate_condition(cond, instance, extra):
                log.status = "skipped"
                log.completed_at = timezone.now()
                log.steps_log = [{"step": "conditions", "result": "Not matched", "condition": cond}]
                log.save(update_fields=["status", "completed_at", "steps_log"])
                return

        steps = []
        for action in automation.actions.order_by("order"):
            result = _execute_action(action, instance, log.company)
            steps.append({"action": action.action_type, "result": result})

        log.status = "success"
        log.steps_log = steps
        log.completed_at = timezone.now()
        log.error_message = ""
        log.save(update_fields=["status", "steps_log", "completed_at", "error_message"])

        automation.execution_count += 1
        automation.last_executed_at = timezone.now()
        automation.save(update_fields=["execution_count", "last_executed_at"])
    except Exception as exc:
        logger.exception("Automation %s failed: %s", automation.id, exc)
        log.status = "failed"
        log.error_message = str(exc)
        log.completed_at = timezone.now()
        log.save(update_fields=["status", "error_message", "completed_at"])
    finally:
        _execution_context.depth = max(0, _get_depth() - 1)


def trigger_automations(trigger_type: str, instance, user=None, extra: dict = None):
    """Find matching active workflows for company & trigger_type, deduplicate, and dispatch via Celery."""
    if _get_depth() >= MAX_AUTOMATION_DEPTH:
        return []

    company = getattr(instance, "company", None)
    if not company:
        return []

    triggers = AutomationTrigger.objects.filter(
        company=company,
        trigger_type=trigger_type,
        automation__is_active=True,
        automation__is_deleted=False,
    ).select_related("automation")

    from apps.automation.tasks import execute_automation_task

    dispatched = []
    # 60-second deduplication window per (automation, trigger, resource)
    bucket = int(timezone.now().timestamp() // 60)
    for trig in triggers:
        raw_key = f"{trig.automation_id}:{trigger_type}:{instance.pk}:{bucket}"
        idem_key = hashlib.sha256(raw_key.encode()).hexdigest()[:48]
        if AutomationExecutionLog.objects.filter(idempotency_key=idem_key).exists():
            continue

        log = AutomationExecutionLog.objects.create(
            company=company,
            branch=getattr(instance, "branch", None),
            created_by=user if (user and getattr(user, "is_authenticated", False)) else None,
            automation=trig.automation,
            trigger_event=trigger_type,
            resource_type=instance.__class__.__name__,
            resource_id=str(instance.pk),
            idempotency_key=idem_key,
            status="queued",
        )
        execute_automation_task.delay(str(log.id), extra or {})
        dispatched.append(str(log.id))
    return dispatched
