from decimal import Decimal
from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.mixins import TenantScopedMixin
from apps.deals.models import Deal, DealStageHistory, Pipeline, PipelineStage
from apps.deals.serializers import (
    DealSerializer,
    DealStageHistorySerializer,
    PipelineSerializer,
    PipelineStageSerializer,
)
from apps.deals.services import create_default_pipeline_for_company


class PipelineViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Pipeline.objects.prefetch_related("stages").all()
    serializer_class = PipelineSerializer
    permission_module = "pipelines"
    action_permission_map = {"reorder_stages": "manage"}

    def list(self, request, *args, **kwargs):
        company = self.get_active_company()
        if company and not Pipeline.objects.filter(company=company).exists():
            create_default_pipeline_for_company(company)
        return super().list(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="reorder-stages")
    @transaction.atomic
    def reorder_stages(self, request, pk=None):
        pipeline = self.get_object()
        stage_ids = request.data.get("stage_ids", [])
        if not isinstance(stage_ids, list):
            return Response({"detail": "Provide stage_ids as an ordered list."}, status=400)
        for idx, sid in enumerate(stage_ids, start=1):
            PipelineStage.objects.filter(pipeline=pipeline, id=sid).update(order=idx)
        return Response(PipelineSerializer(pipeline).data)


class PipelineStageViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = PipelineStage.objects.select_related("pipeline").all()
    serializer_class = PipelineStageSerializer
    permission_module = "pipelines"
    filterset_fields = ["pipeline"]


class DealViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Deal.objects.select_related(
        "customer", "contact", "pipeline", "stage", "assigned_to", "branch"
    ).all()
    serializer_class = DealSerializer
    permission_module = "deals"
    audit_resource_name_field = "title"
    filterset_fields = ["status", "priority", "pipeline", "stage", "customer", "assigned_to"]
    search_fields = ["title", "customer__name", "description"]
    ordering_fields = ["value", "probability", "expected_close_date", "created_at", "title"]

    def perform_create(self, serializer):
        company = self.get_active_company()
        extra = {}
        if not serializer.validated_data.get("pipeline"):
            pipeline = Pipeline.objects.filter(company=company, is_default=True).first()
            if not pipeline:
                pipeline = create_default_pipeline_for_company(company)
            extra["pipeline"] = pipeline
        else:
            pipeline = serializer.validated_data["pipeline"]
        if not serializer.validated_data.get("stage"):
            stage = pipeline.stages.order_by("order").first()
            if stage:
                extra["stage"] = stage
                if "probability" not in serializer.validated_data:
                    extra["probability"] = stage.probability
        if not serializer.validated_data.get("currency") and company:
            extra["currency"] = company.default_currency

        deal = serializer.save(
            company=company,
            branch=serializer.validated_data.get("branch") or self.request.user.branch,
            created_by=self.request.user,
            updated_by=self.request.user,
            **extra,
        )
        if deal.stage_id:
            DealStageHistory.objects.create(
                company=deal.company,
                branch=deal.branch,
                deal=deal,
                to_stage=deal.stage,
                changed_by=self.request.user,
                notes="Deal created",
            )
        from apps.core.audit import record_audit_log

        record_audit_log(
            action="create",
            resource_type="Deal",
            resource_id=deal.id,
            resource_name=deal.title,
            user=self.request.user,
            company=deal.company,
            request=self.request,
        )

    @action(detail=True, methods=["post"], url_path="move-stage")
    @transaction.atomic
    def move_stage(self, request, pk=None):
        deal = self.get_object()
        stage_id = request.data.get("stage_id")
        if not stage_id:
            return Response({"detail": "stage_id is required."}, status=400)

        new_stage = PipelineStage.objects.filter(
            id=stage_id, company=deal.company
        ).first()
        if not new_stage:
            return Response({"detail": "Target pipeline stage not found."}, status=404)

        old_stage = deal.stage
        deal.stage = new_stage
        deal.pipeline = new_stage.pipeline
        deal.probability = new_stage.probability
        if new_stage.is_won:
            deal.status = "won"
            deal.actual_close_date = timezone.now().date()
        elif new_stage.is_lost:
            deal.status = "lost"
            deal.actual_close_date = timezone.now().date()
            if request.data.get("loss_reason"):
                deal.loss_reason = request.data["loss_reason"]
        else:
            deal.status = "open"
            deal.actual_close_date = None

        deal.updated_by = request.user
        deal.save()

        DealStageHistory.objects.create(
            company=deal.company,
            branch=deal.branch,
            deal=deal,
            from_stage=old_stage,
            to_stage=new_stage,
            changed_by=request.user,
            notes=request.data.get("notes", ""),
        )

        if deal.customer_id and deal.status == "won":
            deal.customer.recalculate_health_and_ltv()

        from apps.automation.engine import trigger_automations
        from apps.notifications.services import create_notification

        if deal.assigned_to_id:
            create_notification(
                company=deal.company,
                recipient=deal.assigned_to,
                category="deal",
                title=f"Deal Moved: {deal.title}",
                message=f"Moved to stage '{new_stage.name}' (${deal.value:,.2f}).",
                link=f"/app/#deals/{deal.id}",
            )

        trigger_automations("deal_stage_changed", deal, user=request.user)
        if new_stage.is_won:
            trigger_automations("deal_won", deal, user=request.user)
        elif new_stage.is_lost:
            trigger_automations("deal_lost", deal, user=request.user)

        return Response(DealSerializer(deal).data)

    @action(detail=False, methods=["get"])
    def kanban(self, request):
        company = self.get_active_company()
        pipeline_id = request.query_params.get("pipeline")
        pipeline = None
        if pipeline_id:
            pipeline = Pipeline.objects.filter(company=company, id=pipeline_id).first()
        if not pipeline:
            pipeline = Pipeline.objects.filter(company=company, is_default=True).first()
        if not pipeline:
            pipeline = create_default_pipeline_for_company(company)

        stages = pipeline.stages.order_by("order")
        deals_qs = self.filter_queryset(self.get_queryset()).filter(pipeline=pipeline)
        columns = []
        for st in stages:
            st_deals = [d for d in deals_qs if d.stage_id == st.id]
            total_val = sum((d.value for d in st_deals), Decimal("0.00"))
            columns.append({
                "stage": PipelineStageSerializer(st).data,
                "deal_count": len(st_deals),
                "total_value": float(total_val),
                "deals": DealSerializer(st_deals, many=True).data,
            })
        return Response({
            "pipeline": PipelineSerializer(pipeline).data,
            "columns": columns,
        })

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        deal = self.get_object()
        entries = deal.stage_history.select_related("from_stage", "to_stage", "changed_by").all()
        return Response(DealStageHistorySerializer(entries, many=True).data)

    @action(detail=False, methods=["get"])
    def forecast(self, request):
        qs = self.get_queryset()
        open_deals = qs.filter(status="open")
        total_pipeline = sum((d.value for d in open_deals), Decimal("0.00"))
        weighted = sum((d.weighted_value for d in open_deals), Decimal("0.00"))
        won_val = qs.filter(status="won").aggregate(s=Sum("value"))["s"] or Decimal("0.00")
        lost_val = qs.filter(status="lost").aggregate(s=Sum("value"))["s"] or Decimal("0.00")
        won_cnt = qs.filter(status="won").count()
        lost_cnt = qs.filter(status="lost").count()
        closed_cnt = won_cnt + lost_cnt
        win_rate = round((won_cnt / closed_cnt) * 100, 1) if closed_cnt else 0.0

        by_stage = list(
            open_deals.values("stage__name", "stage__color", "stage__order")
            .annotate(count=Count("id"), total=Sum("value"))
            .order_by("stage__order")
        )
        for row in by_stage:
            row["total"] = float(row["total"] or 0)

        return Response({
            "open_deals_count": open_deals.count(),
            "total_pipeline_value": float(total_pipeline),
            "weighted_forecast_value": float(weighted),
            "won_value": float(won_val),
            "lost_value": float(lost_val),
            "win_rate": win_rate,
            "by_stage": by_stage,
        })
