from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.companies.views import BranchViewSet

router = DefaultRouter()
router.register("", BranchViewSet, basename="branch")

urlpatterns = [path("", include(router.urls))]
