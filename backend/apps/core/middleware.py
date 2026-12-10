from django.utils.deprecation import MiddlewareMixin
from apps.core.audit import get_client_ip


class TenantSecurityMiddleware(MiddlewareMixin):
    def process_request(self, request):
        request.client_ip = get_client_ip(request)

    def process_response(self, request, response):
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        return response
