from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.deals.views import PipelineStageViewSet, PipelineViewSet

router = DefaultRouter()
router.register("stages", PipelineStageViewSet, basename="pipeline-stage")
router.register("", PipelineViewSet, basename="pipeline")

urlpatterns = [path("", include(router.urls))]
