from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.tasks.views import ActivityViewSet

router = DefaultRouter()
router.register("", ActivityViewSet, basename="activity")

urlpatterns = [path("", include(router.urls))]
