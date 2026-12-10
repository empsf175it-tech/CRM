from celery import shared_task


@shared_task
def execute_automation_task(log_id: str, extra: dict = None):
    from apps.automation.engine import run_automation_log

    run_automation_log(log_id, extra or {})
    return {"log_id": log_id}
