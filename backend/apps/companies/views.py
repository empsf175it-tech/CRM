from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.companies.models import Company, Branch, Department, Team
from apps.companies.serializers import (
    CompanySerializer,
    BranchSerializer,
    DepartmentSerializer,
    TeamSerializer,
)
from apps.core.audit import record_audit_log
from apps.core.mixins import TenantScopedMixin
from apps.core.permissions import HasModulePermission


class CompanyViewSet(viewsets.ModelViewSet):
    serializer_class = CompanySerializer
    permission_classes = [IsAuthenticated, HasModulePermission]
    permission_module = "companies"
    search_fields = ["name", "industry", "email", "city", "country"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or getattr(user, "role_slug", "") == "super_admin":
            return Company.objects.all()
        if user.company_id:
            return Company.objects.filter(id=user.company_id)
        return Company.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        if not (user.is_superuser or getattr(user, "role_slug", "") == "super_admin"):
            raise PermissionDenied("Only Super Administrators can create additional companies.")
        instance = serializer.save()
        record_audit_log(
            action="create",
            resource_type="Company",
            resource_id=instance.id,
            resource_name=instance.name,
            user=user,
            company=instance,
            request=self.request,
        )

    def perform_update(self, serializer):
        instance = serializer.save()
        record_audit_log(
            action="update",
            resource_type="Company",
            resource_id=instance.id,
            resource_name=instance.name,
            user=self.request.user,
            company=instance,
            request=self.request,
        )

    @action(detail=False, methods=["get", "patch"], url_path="current")
    def current(self, request):
        company = request.user.company
        if not company:
            return Response({"detail": "No company assigned to current user."}, status=404)
        if request.method == "PATCH":
            if not (
                request.user.is_superuser
                or getattr(request.user, "role_slug", "") in ("super_admin", "company_admin")
            ):
                raise PermissionDenied("Only administrators can update company settings.")
            serializer = self.get_serializer(company, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            record_audit_log(
                action="update",
                resource_type="Company",
                resource_id=company.id,
                resource_name=company.name,
                user=request.user,
                company=company,
                request=request,
            )
            return Response(serializer.data)
        return Response(self.get_serializer(company).data)


class BranchViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Branch.objects.select_related("company", "manager").all()
    serializer_class = BranchSerializer
    permission_module = "branches"
    filterset_fields = ["is_active", "is_headquarters", "country", "city"]
    search_fields = ["name", "code", "city", "email"]
    ordering_fields = ["name", "created_at"]


class DepartmentViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Department.objects.select_related("company", "branch", "head").all()
    serializer_class = DepartmentSerializer
    permission_module = "employees"
    filterset_fields = ["branch"]
    search_fields = ["name", "code"]


class TeamViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Team.objects.select_related("company", "branch", "department", "lead").prefetch_related("members").all()
    serializer_class = TeamSerializer
    permission_module = "employees"
    filterset_fields = ["branch", "department"]
    search_fields = ["name"]
