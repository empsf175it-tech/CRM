from django.contrib import admin
from apps.marketing.models import (
    CampaignAudience,
    EmailSequence,
    LandingPage,
    MarketingCampaign,
    WebForm,
    WebFormSubmission,
)

admin.site.register(MarketingCampaign)
admin.site.register(CampaignAudience)
admin.site.register(EmailSequence)
admin.site.register(LandingPage)
admin.site.register(WebForm)
admin.site.register(WebFormSubmission)
