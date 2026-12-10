import mimetypes
import os
from django.conf import settings
from django.db import models
from apps.core.models import TenantModel
from apps.core.validators import sanitize_filename, validate_upload_file


class DocumentCategory(TenantModel):
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=255, blank=True, default="")
    color = models.CharField(max_length=24, default="#6366f1")

    class Meta:
        verbose_name_plural = "Document Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Document(TenantModel):
    ACCESS_LEVELS = [
        ("company", "Company-Wide"),
        ("private", "Private (Owner & Admins)"),
        ("restricted", "Restricted (Selected Users)"),
    ]

    title = models.CharField(max_length=220, db_index=True)
    description = models.TextField(blank=True, default="")
    category = models.ForeignKey(
        DocumentCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name="documents"
    )
    file = models.FileField(upload_to="crm_documents/%Y/%m/", validators=[validate_upload_file])
    file_name = models.CharField(max_length=255, blank=True, default="")
    file_size = models.PositiveBigIntegerField(default=0)
    mime_type = models.CharField(max_length=120, blank=True, default="application/octet-stream")
    version_number = models.PositiveIntegerField(default=1)

    access_level = models.CharField(max_length=20, choices=ACCESS_LEVELS, default="company", db_index=True)
    shared_with = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="shared_documents"
    )

    customer = models.ForeignKey("customers.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="documents")
    deal = models.ForeignKey("deals.Deal", on_delete=models.SET_NULL, null=True, blank=True, related_name="documents")
    lead = models.ForeignKey("leads.Lead", on_delete=models.SET_NULL, null=True, blank=True, related_name="documents")
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="employee_documents"
    )
    tags = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-updated_at"]

    def save(self, *args, **kwargs):
        if self.file:
            self.file_name = sanitize_filename(os.path.basename(self.file.name))
            try:
                self.file_size = self.file.size
            except Exception:
                pass
            guessed, _ = mimetypes.guess_type(self.file_name)
            if guessed:
                self.mime_type = guessed
        super().save(*args, **kwargs)

    def can_user_access(self, user) -> bool:
        if user.is_superuser or user.role_slug in ("super_admin", "company_admin"):
            return self.company_id == user.company_id or user.is_superuser
        if self.company_id != user.company_id:
            return False
        if self.access_level == "company":
            return True
        if self.created_by_id == user.id or self.employee_id == user.id:
            return True
        if self.access_level == "restricted":
            return self.shared_with.filter(id=user.id).exists()
        return False

    def __str__(self):
        return f"{self.title} (v{self.version_number})"


class DocumentVersion(TenantModel):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="versions")
    version_number = models.PositiveIntegerField()
    file = models.FileField(upload_to="crm_documents/versions/%Y/%m/", validators=[validate_upload_file])
    file_size = models.PositiveBigIntegerField(default=0)
    change_notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-version_number"]
