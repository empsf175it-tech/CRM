from django.db.models import Q
from django.http import FileResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.core.mixins import TenantScopedMixin
from apps.core.validators import validate_upload_file
from apps.documents.models import Document, DocumentCategory, DocumentVersion
from apps.documents.serializers import (
    DocumentCategorySerializer,
    DocumentSerializer,
    DocumentVersionSerializer,
)


class DocumentCategoryViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = DocumentCategory.objects.all()
    serializer_class = DocumentCategorySerializer
    permission_module = "documents"


class DocumentViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Document.objects.select_related(
        "category", "customer", "deal", "lead", "employee", "created_by"
    ).prefetch_related("versions", "shared_with").all()
    serializer_class = DocumentSerializer
    permission_module = "documents"
    audit_resource_name_field = "title"
    filterset_fields = ["category", "access_level", "customer", "deal", "lead", "employee"]
    search_fields = ["title", "description", "file_name"]
    ordering_fields = ["created_at", "updated_at", "title", "file_size"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser or user.role_slug in ("super_admin", "company_admin"):
            return qs
        return qs.filter(
            Q(access_level="company")
            | Q(created_by=user)
            | Q(employee=user)
            | Q(access_level="restricted", shared_with=user)
        ).distinct()

    def perform_create(self, serializer):
        doc = super().perform_create(serializer)
        DocumentVersion.objects.create(
            company=doc.company,
            branch=doc.branch,
            created_by=self.request.user,
            updated_by=self.request.user,
            document=doc,
            version_number=1,
            file=doc.file,
            file_size=doc.file_size,
            change_notes="Initial upload",
        )

    @action(detail=True, methods=["post"], url_path="upload-version")
    def upload_version(self, request, pk=None):
        doc = self.get_object()
        if not doc.can_user_access(request.user):
            raise PermissionDenied("You do not have access to this document.")
        new_file = request.FILES.get("file")
        if not new_file:
            return Response({"detail": "Provide a file to upload."}, status=400)
        validate_upload_file(new_file)

        doc.version_number += 1
        doc.file = new_file
        doc.updated_by = request.user
        doc.save()

        ver = DocumentVersion.objects.create(
            company=doc.company,
            branch=doc.branch,
            created_by=request.user,
            updated_by=request.user,
            document=doc,
            version_number=doc.version_number,
            file=doc.file,
            file_size=doc.file_size,
            change_notes=request.data.get("change_notes", f"Version {doc.version_number}"),
        )
        return Response(
            {
                "document": DocumentSerializer(doc).data,
                "version": DocumentVersionSerializer(ver).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        doc = self.get_object()
        if not doc.can_user_access(request.user):
            raise PermissionDenied("Access denied to this document.")
        if not doc.file:
            return Response({"detail": "No file attached."}, status=404)
        inline = request.query_params.get("preview") == "1"
        resp = FileResponse(doc.file.open("rb"), content_type=doc.mime_type)
        disp = "inline" if inline else "attachment"
        resp["Content-Disposition"] = f'{disp}; filename="{doc.file_name}"'
        return resp
