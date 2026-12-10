from django.db.models import Avg, Count
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.mixins import TenantScopedMixin
from apps.support.models import KnowledgeBaseArticle, SupportTicket, TicketComment
from apps.support.serializers import (
    KnowledgeBaseArticleSerializer,
    SupportTicketSerializer,
    TicketCommentSerializer,
)


class SupportTicketViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = SupportTicket.objects.select_related("customer", "contact", "assigned_to", "branch").all()
    serializer_class = SupportTicketSerializer
    permission_module = "tickets"
    audit_resource_name_field = "ticket_number"
    filterset_fields = ["status", "priority", "category", "assigned_to", "customer"]
    search_fields = ["ticket_number", "subject", "description", "customer__name"]
    ordering_fields = ["created_at", "priority", "status", "satisfaction_rating"]

    def perform_create(self, serializer):
        ticket = super().perform_create(serializer)
        from apps.automation.engine import trigger_automations
        from apps.notifications.services import create_notification

        if ticket.assigned_to_id:
            create_notification(
                company=ticket.company,
                recipient=ticket.assigned_to,
                category="ticket",
                priority="high" if ticket.priority in ("high", "urgent") else "normal",
                title=f"New Ticket {ticket.ticket_number}",
                message=f"{ticket.subject} ({ticket.priority.upper()})",
                link="/app/#support",
            )
        trigger_automations("ticket_created", ticket, user=self.request.user)

    def perform_update(self, serializer):
        old_status = serializer.instance.status
        ticket = super().perform_update(serializer)
        update_fields = []
        if old_status == "new" and ticket.status != "new" and not ticket.first_response_at:
            ticket.first_response_at = timezone.now()
            ticket.response_time_minutes = max(
                0, int((ticket.first_response_at - ticket.created_at).total_seconds() / 60)
            )
            update_fields.extend(["first_response_at", "response_time_minutes"])
        if ticket.status in ("resolved", "closed") and not ticket.resolved_at:
            ticket.resolved_at = timezone.now()
            update_fields.append("resolved_at")
        if update_fields:
            ticket.save(update_fields=update_fields)

    @action(detail=True, methods=["get", "post"])
    def comments(self, request, pk=None):
        ticket = self.get_object()
        if request.method == "POST":
            ser = TicketCommentSerializer(data={**request.data, "ticket": str(ticket.id)})
            ser.is_valid(raise_exception=True)
            comment = ser.save(
                company=ticket.company,
                branch=ticket.branch,
                created_by=request.user,
                updated_by=request.user,
                author=request.user,
            )
            if not ticket.first_response_at and not comment.is_internal:
                ticket.first_response_at = timezone.now()
                ticket.response_time_minutes = max(
                    0, int((ticket.first_response_at - ticket.created_at).total_seconds() / 60)
                )
                ticket.save(update_fields=["first_response_at", "response_time_minutes"])
            return Response(TicketCommentSerializer(comment).data, status=status.HTTP_201_CREATED)
        return Response(TicketCommentSerializer(ticket.comments.select_related("author").all(), many=True).data)

    @action(detail=True, methods=["post"])
    def feedback(self, request, pk=None):
        ticket = self.get_object()
        rating = request.data.get("satisfaction_rating")
        if rating is not None:
            rating = int(rating)
            if not (1 <= rating <= 5):
                return Response({"detail": "Rating must be between 1 and 5."}, status=400)
            ticket.satisfaction_rating = rating
        ticket.customer_feedback = request.data.get("customer_feedback", ticket.customer_feedback)
        ticket.save(update_fields=["satisfaction_rating", "customer_feedback", "updated_at"])
        return Response(SupportTicketSerializer(ticket).data)

    @action(detail=False, methods=["get"])
    def analytics(self, request):
        qs = self.get_queryset()
        return Response({
            "total_tickets": qs.count(),
            "open_tickets": qs.filter(status__in=["new", "open", "in_progress", "waiting"]).count(),
            "resolved_tickets": qs.filter(status__in=["resolved", "closed"]).count(),
            "avg_response_minutes": round(
                float(qs.exclude(response_time_minutes__isnull=True).aggregate(a=Avg("response_time_minutes"))["a"] or 0),
                1,
            ),
            "avg_csat": round(
                float(qs.exclude(satisfaction_rating__isnull=True).aggregate(a=Avg("satisfaction_rating"))["a"] or 0),
                2,
            ),
            "by_status": list(qs.values("status").annotate(count=Count("id"))),
            "by_priority": list(qs.values("priority").annotate(count=Count("id"))),
            "by_category": list(qs.values("category").annotate(count=Count("id"))),
        })


class KnowledgeBaseViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = KnowledgeBaseArticle.objects.select_related("created_by").all()
    serializer_class = KnowledgeBaseArticleSerializer
    permission_module = "tickets"
    audit_resource_name_field = "title"
    filterset_fields = ["category", "is_published"]
    search_fields = ["title", "summary", "content", "category"]

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.views_count += 1
        instance.save(update_fields=["views_count"])
        return Response(self.get_serializer(instance).data)

    @action(detail=True, methods=["post"])
    def helpful(self, request, pk=None):
        article = self.get_object()
        article.helpful_count += 1
        article.save(update_fields=["helpful_count"])
        return Response({"helpful_count": article.helpful_count})
