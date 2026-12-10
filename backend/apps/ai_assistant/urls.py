from django.urls import path
from apps.ai_assistant.views import AIChatAssistantView, AIIntelligenceHubView, AIStatusView

urlpatterns = [
    path("status/", AIStatusView.as_view(), name="ai-status"),
    path("chat/", AIChatAssistantView.as_view(), name="ai-chat"),
    path("intelligence/", AIIntelligenceHubView.as_view(), name="ai-intelligence"),
]
