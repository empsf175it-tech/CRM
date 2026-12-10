from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.customers.views import (
    CustomerCategoryViewSet,
    CustomerRelationshipViewSet,
    CustomerSegmentViewSet,
    CustomerViewSet,
)

router = DefaultRouter()
router.register("categories", CustomerCategoryViewSet, basename="customer-category")
router.register("segments", CustomerSegmentViewSet, basename="customer-segment")
router.register("relationships", CustomerRelationshipViewSet, basename="customer-relationship")
router.register("", CustomerViewSet, basename="customer")

urlpatterns = [path("", include(router.urls))]
