from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.automation.views import AutomationExecutionLogViewSet, AutomationViewSet

router = DefaultRouter()
router.register("logs", AutomationExecutionLogViewSet, basename="automation-log")
router.register("", AutomationViewSet, basename="automation")

urlpatterns = [path("", include(router.urls))]
