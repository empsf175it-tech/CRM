import os
import re
from django.conf import settings
from django.core.exceptions import ValidationError


def validate_upload_file(uploaded_file):
    max_mb = getattr(settings, "MAX_UPLOAD_SIZE_MB", 20)
    if uploaded_file.size > max_mb * 1024 * 1024:
        raise ValidationError(f"File exceeds maximum allowed size of {max_mb} MB.")

    ext = os.path.splitext(uploaded_file.name)[1].lower()
    allowed = getattr(settings, "ALLOWED_UPLOAD_EXTENSIONS", set())
    if allowed and ext not in allowed:
        raise ValidationError(
            f"File extension '{ext}' is not allowed. Allowed types: {', '.join(sorted(allowed))}"
        )


def sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename)
    return re.sub(r"[^A-Za-z0-9._-]", "_", base)[:180]
