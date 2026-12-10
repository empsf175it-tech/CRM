from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.marketing.views import (
    CampaignAudienceViewSet,
    EmailSequenceViewSet,
    LandingPageViewSet,
    MarketingCampaignViewSet,
    PublicWebFormSubmitView,
    WebFormViewSet,
)

router = DefaultRouter()
router.register("campaigns", MarketingCampaignViewSet, basename="marketing-campaign")
router.register("audiences", CampaignAudienceViewSet, basename="campaign-audience")
router.register("sequences", EmailSequenceViewSet, basename="email-sequence")
router.register("landing-pages", LandingPageViewSet, basename="landing-page")
router.register("forms", WebFormViewSet, basename="web-form")

urlpatterns = [
    path("forms/<slug:slug>/submit/", PublicWebFormSubmitView.as_view(), name="public-webform-submit"),
    path("", include(router.urls)),
]
