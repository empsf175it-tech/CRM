from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import record_audit_log
from apps.core.mixins import TenantScopedMixin
from apps.core.permissions import HasModulePermission
from apps.reports.models import SavedReport
from apps.reports.services import export_report_response, run_crm_report


class SavedReportSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True, default="")

    class Meta:
        model = SavedReport
        fields = [
            "id", "name", "description", "report_type", "config",
            "schedule_frequency", "is_shared", "shared_roles",
            "created_by_name", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class SavedReportViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = SavedReport.objects.select_related("created_by").all()
    serializer_class = SavedReportSerializer
    permission_module = "reports"
    action_permission_map = {"export": "export"}
    filterset_fields = ["report_type", "is_shared", "schedule_frequency"]
    search_fields = ["name", "description"]

    @action(detail=True, methods=["get"])
    def run(self, request, pk=None):
        saved = self.get_object()
        cfg = saved.config or {}
        data = run_crm_report(
            company=saved.company,
            report_type=saved.report_type,
            start_date=request.query_params.get("start_date") or cfg.get("start_date"),
            end_date=request.query_params.get("end_date") or cfg.get("end_date"),
            group_by=cfg.get("group_by"),
        )
        return Response(data)


class ReportGenerateView(APIView):
    permission_classes = [IsAuthenticated, HasModulePermission]
    permission_module = "reports"

    def get(self, request):
        report_type = request.query_params.get("type", "sales").lower()
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        fmt = request.query_params.get("export")

        data = run_crm_report(
            company=request.user.company,
            report_type=report_type,
            start_date=start_date,
            end_date=end_date,
        )
        if fmt in ("csv", "xlsx", "pdf"):
            record_audit_log(
                action="export",
                resource_type="Report",
                resource_name=f"{report_type} ({fmt})",
                user=request.user,
                company=request.user.company,
                request=request,
            )
            return export_report_response(data, fmt=fmt, title=f"{report_type.title()} Report")
        return Response(data)
