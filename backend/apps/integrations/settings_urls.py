from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.integrations.views import (
    APIKeyViewSet,
    AuditLogViewSet,
    BackupExportView,
    CustomFieldValueViewSet,
    CustomFieldViewSet,
    CustomModuleRecordViewSet,
    CustomModuleViewSet,
)

router = DefaultRouter()
router.register("custom-fields", CustomFieldViewSet, basename="custom-field")
router.register("custom-field-values", CustomFieldValueViewSet, basename="custom-field-value")
router.register("custom-modules", CustomModuleViewSet, basename="custom-module")
router.register("custom-module-records", CustomModuleRecordViewSet, basename="custom-module-record")
router.register("api-keys", APIKeyViewSet, basename="api-key")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")

urlpatterns = [
    path("backup/", BackupExportView.as_view(), name="settings-backup"),
    path("", include(router.urls)),
]
