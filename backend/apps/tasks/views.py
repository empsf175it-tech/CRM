from datetime import timedelta
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.mixins import TenantScopedMixin
from apps.tasks.models import Activity, Task, TaskAttachment, TaskComment
from apps.tasks.serializers import (
    ActivitySerializer,
    TaskAttachmentSerializer,
    TaskCommentSerializer,
    TaskSerializer,
)


class TaskViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Task.objects.select_related(
        "assigned_to", "lead", "customer", "contact", "deal", "branch"
    ).all()
    serializer_class = TaskSerializer
    permission_module = "tasks"
    audit_resource_name_field = "title"
    filterset_fields = ["status", "priority", "task_type", "assigned_to", "lead", "customer", "deal"]
    search_fields = ["title", "description", "customer__name", "lead__first_name", "deal__title"]
    ordering_fields = ["due_date", "priority", "created_at", "status"]

    def perform_create(self, serializer):
        task = super().perform_create(serializer)
        if task.assigned_to_id and task.assigned_to_id != self.request.user.id:
            from apps.notifications.services import create_notification

            create_notification(
                company=task.company,
                recipient=task.assigned_to,
                category="task",
                title="New Task Assigned",
                message=f"You were assigned task '{task.title}'.",
                link="/app/#tasks",
            )

    def perform_update(self, serializer):
        old_status = serializer.instance.status
        task = super().perform_update(serializer)
        if old_status != "completed" and task.status == "completed":
            self._handle_task_completion(task)

    def _handle_task_completion(self, task):
        task.completed_at = timezone.now()
        task.save(update_fields=["completed_at"])

        # Spawn next occurrence if recurring
        if task.is_recurring and task.recurrence_rule and task.due_date:
            delta_map = {
                "daily": timedelta(days=1),
                "weekly": timedelta(days=7),
                "monthly": timedelta(days=30),
            }
            delta = delta_map.get(task.recurrence_rule)
            if delta:
                Task.objects.create(
                    company=task.company,
                    branch=task.branch,
                    created_by=self.request.user,
                    updated_by=self.request.user,
                    title=task.title,
                    description=task.description,
                    task_type=task.task_type,
                    priority=task.priority,
                    status="todo",
                    due_date=task.due_date + delta,
                    is_recurring=True,
                    recurrence_rule=task.recurrence_rule,
                    assigned_to=task.assigned_to,
                    lead=task.lead,
                    customer=task.customer,
                    contact=task.contact,
                    deal=task.deal,
                )

        from apps.automation.engine import trigger_automations

        trigger_automations("task_completed", task, user=self.request.user)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        task = self.get_object()
        task.status = "completed"
        task.save(update_fields=["status", "updated_at"])
        self._handle_task_completion(task)
        return Response(TaskSerializer(task).data)

    @action(detail=True, methods=["get", "post"])
    def comments(self, request, pk=None):
        task = self.get_object()
        if request.method == "POST":
            ser = TaskCommentSerializer(data={**request.data, "task": str(task.id)})
            ser.is_valid(raise_exception=True)
            comment = ser.save(
                company=task.company,
                branch=task.branch,
                created_by=request.user,
                updated_by=request.user,
            )
            return Response(TaskCommentSerializer(comment).data, status=status.HTTP_201_CREATED)
        return Response(TaskCommentSerializer(task.comments.select_related("created_by").all(), many=True).data)

    @action(detail=True, methods=["get", "post"])
    def attachments(self, request, pk=None):
        task = self.get_object()
        if request.method == "POST":
            ser = TaskAttachmentSerializer(data={"task": str(task.id), "file": request.FILES.get("file")})
            ser.is_valid(raise_exception=True)
            att = ser.save(
                company=task.company,
                branch=task.branch,
                created_by=request.user,
                updated_by=request.user,
            )
            return Response(TaskAttachmentSerializer(att).data, status=status.HTTP_201_CREATED)
        return Response(TaskAttachmentSerializer(task.attachments.all(), many=True).data)

    @action(detail=False, methods=["get"])
    def overdue(self, request):
        qs = self.get_queryset().filter(
            status__in=["todo", "in_progress"], due_date__lt=timezone.now()
        )
        return Response(TaskSerializer(qs, many=True).data)


class ActivityViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Activity.objects.select_related(
        "created_by", "lead", "customer", "contact", "deal"
    ).all()
    serializer_class = ActivitySerializer
    permission_module = "tasks"
    audit_resource_name_field = "title"
    filterset_fields = ["activity_type", "lead", "customer", "contact", "deal"]
    search_fields = ["title", "description", "outcome"]
    ordering_fields = ["performed_at", "created_at"]
