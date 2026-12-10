from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.integrations.views import IntegrationConfigurationViewSet

router = DefaultRouter()
router.register("", IntegrationConfigurationViewSet, basename="integration-config")

urlpatterns = [path("", include(router.urls))]
