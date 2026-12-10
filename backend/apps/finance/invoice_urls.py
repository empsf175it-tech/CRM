from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.finance.views import InvoiceViewSet, TaxRateViewSet

router = DefaultRouter()
router.register("tax-rates", TaxRateViewSet, basename="tax-rate")
router.register("", InvoiceViewSet, basename="invoice")

urlpatterns = [path("", include(router.urls))]
