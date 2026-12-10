from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.audit import record_audit_log
from apps.core.permissions import HasModulePermission


class TenantScopedMixin:
    """
    Enforces strict multi-tenant & branch isolation, automatic tenant assignment,
    soft deletion, audit logging, and bulk operations.
    """

    permission_classes = [IsAuthenticated, HasModulePermission]
    permission_module = None
    audit_resource_name_field = "name"

    def get_active_company(self):
        user = self.request.user
        if user.is_superuser or getattr(user, "role_slug", "") == "super_admin":
            override_id = (
                self.request.query_params.get("company_id")
                or self.request.headers.get("X-Company-ID")
            )
            if override_id:
                from apps.companies.models import Company

                company = Company.objects.filter(id=override_id).first()
                if company:
                    return company
        return user.company

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if not user.is_authenticated:
            return qs.none()

        company = self.get_active_company()
        if hasattr(qs.model, "company"):
            if company is None:
                if user.is_superuser or getattr(user, "role_slug", "") == "super_admin":
                    return qs
                return qs.none()
            qs = qs.filter(company=company)

        # Branch-level isolation if user is restricted to a branch
        if (
            hasattr(qs.model, "branch")
            and getattr(user, "is_branch_restricted", False)
            and user.branch_id
            and not (user.is_superuser or getattr(user, "role_slug", "") in ("super_admin", "company_admin"))
        ):
            qs = qs.filter(branch_id=user.branch_id)

        return qs

    def _get_resource_label(self, instance):
        for attr in (self.audit_resource_name_field, "title", "name", "full_name", "invoice_number", "ticket_number", "email"):
            val = getattr(instance, attr, None)
            if val:
                return str(val)
        return str(instance)

    def perform_create(self, serializer):
        company = self.get_active_company()
        if company is None and hasattr(serializer.Meta.model, "company"):
            raise ValidationError({"company": "User must belong to a company to create records."})

        save_kwargs = {}
        model_fields = {f.name for f in serializer.Meta.model._meta.get_fields()}
        if "company" in model_fields:
            save_kwargs["company"] = company
        if "branch" in model_fields and not serializer.validated_data.get("branch"):
            if self.request.user.branch_id:
                save_kwargs["branch_id"] = self.request.user.branch_id
        if "created_by" in model_fields:
            save_kwargs["created_by"] = self.request.user
        if "updated_by" in model_fields:
            save_kwargs["updated_by"] = self.request.user

        instance = serializer.save(**save_kwargs)
        record_audit_log(
            action="create",
            resource_type=instance.__class__.__name__,
            resource_id=instance.pk,
            resource_name=self._get_resource_label(instance),
            user=self.request.user,
            company=company,
            request=self.request,
        )
        return instance

    def perform_update(self, serializer):
        save_kwargs = {}
        model_fields = {f.name for f in serializer.Meta.model._meta.get_fields()}
        if "updated_by" in model_fields:
            save_kwargs["updated_by"] = self.request.user
        # Never allow changing company to another tenant
        if "company" in serializer.validated_data:
            if serializer.validated_data["company"].id != serializer.instance.company_id:
                raise PermissionDenied("Cannot transfer record across companies.")
        instance = serializer.save(**save_kwargs)
        record_audit_log(
            action="update",
            resource_type=instance.__class__.__name__,
            resource_id=instance.pk,
            resource_name=self._get_resource_label(instance),
            user=self.request.user,
            company=getattr(instance, "company", self.request.user.company),
            request=self.request,
        )
        return instance

    def perform_destroy(self, instance):
        company = getattr(instance, "company", self.request.user.company)
        label = self._get_resource_label(instance)
        pk = instance.pk
        model_name = instance.__class__.__name__
        if hasattr(instance, "soft_delete"):
            instance.soft_delete(user=self.request.user)
        else:
            instance.delete()
        record_audit_log(
            action="delete",
            resource_type=model_name,
            resource_id=pk,
            resource_name=label,
            user=self.request.user,
            company=company,
            request=self.request,
        )

    @action(detail=False, methods=["post"], url_path="bulk-delete")
    def bulk_delete(self, request):
        from apps.core.permissions import user_has_permission

        if self.permission_module and not user_has_permission(
            request.user, self.permission_module, "delete"
        ):
            raise PermissionDenied("You do not have permission to delete records in this module.")

        ids = request.data.get("ids", [])
        if not isinstance(ids, list) or not ids:
            raise ValidationError({"ids": "Provide a non-empty list of IDs."})

        qs = self.get_queryset().filter(id__in=ids)
        count = qs.count()
        if hasattr(qs, "soft_delete"):
            qs.soft_delete(user=request.user)
        else:
            qs.delete()

        record_audit_log(
            action="delete",
            resource_type=self.get_queryset().model.__name__,
            resource_name=f"Bulk delete ({count} records)",
            user=request.user,
            company=self.get_active_company(),
            changes={"ids": [str(i) for i in ids], "deleted_count": count},
            request=request,
        )
        return Response({"deleted_count": count}, status=status.HTTP_200_OK)
