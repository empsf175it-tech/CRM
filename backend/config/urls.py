from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from apps.core.frontend_views import FrontendPageView

urlpatterns = [
    path("django-admin/", admin.site.urls),
    # API Documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # Core API Routes
    path("api/auth/", include("apps.accounts.auth_urls")),
    path("api/users/", include("apps.accounts.user_urls")),
    path("api/companies/", include("apps.companies.company_urls")),
    path("api/branches/", include("apps.companies.branch_urls")),
    path("api/dashboard/", include("apps.dashboard.urls")),
    path("api/leads/", include("apps.leads.urls")),
    path("api/customers/", include("apps.customers.urls")),
    path("api/contacts/", include("apps.contacts.urls")),
    path("api/deals/", include("apps.deals.deal_urls")),
    path("api/pipelines/", include("apps.deals.pipeline_urls")),
    path("api/tasks/", include("apps.tasks.task_urls")),
    path("api/activities/", include("apps.tasks.activity_urls")),
    path("api/calendar/", include("apps.calendar.urls")),
    path("api/communications/", include("apps.communications.urls")),
    path("api/marketing/", include("apps.marketing.urls")),
    path("api/tickets/", include("apps.support.urls")),
    path("api/reports/", include("apps.reports.urls")),
    path("api/employees/", include("apps.employees.urls")),
    path("api/invoices/", include("apps.finance.invoice_urls")),
    path("api/payments/", include("apps.finance.payment_urls")),
    path("api/documents/", include("apps.documents.urls")),
    path("api/notifications/", include("apps.notifications.urls")),
    path("api/automations/", include("apps.automation.urls")),
    path("api/ai/", include("apps.ai_assistant.urls")),
    path("api/settings/", include("apps.integrations.settings_urls")),
    path("api/integrations/", include("apps.integrations.integration_urls")),
    path("api/search/", include("apps.integrations.search_urls")),
    # Frontend SPA & Standalone Auth Pages
    path("", FrontendPageView.as_view(template_name="index.html"), name="frontend-index"),
    path("login.html", FrontendPageView.as_view(template_name="login.html"), name="frontend-login"),
    path("login/", FrontendPageView.as_view(template_name="login.html"), name="frontend-login-slash"),
    path("register.html", FrontendPageView.as_view(template_name="register.html"), name="frontend-register"),
    path("register/", FrontendPageView.as_view(template_name="register.html"), name="frontend-register-slash"),
    path("dashboard.html", FrontendPageView.as_view(template_name="dashboard.html"), name="frontend-dashboard"),
    path("app/", FrontendPageView.as_view(template_name="dashboard.html"), name="frontend-app"),
    path("app/<path:subpath>", FrontendPageView.as_view(template_name="dashboard.html"), name="frontend-app-sub"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static("/assets/", document_root=settings.FRONTEND_DIR / "assets")
    urlpatterns += static("/pages/", document_root=settings.FRONTEND_DIR / "pages")
    urlpatterns += static("/components/", document_root=settings.FRONTEND_DIR / "components")
