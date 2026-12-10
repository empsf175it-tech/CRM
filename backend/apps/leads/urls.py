from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.leads.views import LeadAssignmentRuleViewSet, LeadSourceViewSet, LeadViewSet

router = DefaultRouter()
router.register("sources", LeadSourceViewSet, basename="lead-source")
router.register("assignment-rules", LeadAssignmentRuleViewSet, basename="lead-assignment-rule")
router.register("", LeadViewSet, basename="lead")

urlpatterns = [path("", include(router.urls))]
