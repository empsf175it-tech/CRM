from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.documents.views import DocumentCategoryViewSet, DocumentViewSet

router = DefaultRouter()
router.register("categories", DocumentCategoryViewSet, basename="document-category")
router.register("", DocumentViewSet, basename="document")

urlpatterns = [path("", include(router.urls))]
