from django.contrib import admin
from apps.documents.models import Document, DocumentCategory, DocumentVersion

admin.site.register(DocumentCategory)
admin.site.register(Document)
admin.site.register(DocumentVersion)
