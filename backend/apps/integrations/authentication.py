import hashlib
from django.utils import timezone
from rest_framework import authentication, exceptions


class APIKeyAuthentication(authentication.BaseAuthentication):
    """Authenticates external API integrations via X-API-Key header."""

    keyword = "X-API-Key"

    def authenticate(self, request):
        raw_key = request.headers.get(self.keyword)
        if not raw_key:
            return None

        from apps.integrations.models import APIKey

        key_hash = hashlib.sha256(raw_key.strip().encode("utf-8")).hexdigest()
        api_key = (
            APIKey.objects.select_related("owner", "company")
            .filter(key_hash=key_hash, is_active=True)
            .first()
        )
        if not api_key:
            raise exceptions.AuthenticationFailed("Invalid or revoked API key.")
        if api_key.expires_at and api_key.expires_at < timezone.now():
            raise exceptions.AuthenticationFailed("API key has expired.")
        if not api_key.owner.is_active:
            raise exceptions.AuthenticationFailed("API key owner account is inactive.")

        APIKey.objects.filter(id=api_key.id).update(last_used_at=timezone.now())
        return (api_key.owner, api_key)
