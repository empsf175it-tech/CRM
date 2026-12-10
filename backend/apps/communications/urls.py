from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.communications.views import (
    ChatRoomViewSet,
    CommunicationLogViewSet,
    EmailLogViewSet,
    EmailTemplateViewSet,
    EmailTrackingPixelView,
    SendEmailView,
    SendSMSView,
    SendWhatsAppView,
)

router = DefaultRouter()
router.register("templates", EmailTemplateViewSet, basename="email-template")
router.register("emails", EmailLogViewSet, basename="email-log")
router.register("logs", CommunicationLogViewSet, basename="communication-log")
router.register("chat-rooms", ChatRoomViewSet, basename="chat-room")

urlpatterns = [
    path("send-email/", SendEmailView.as_view(), name="comm-send-email"),
    path("send-whatsapp/", SendWhatsAppView.as_view(), name="comm-send-whatsapp"),
    path("send-sms/", SendSMSView.as_view(), name="comm-send-sms"),
    path("track/<uuid:token>/", EmailTrackingPixelView.as_view(), name="comm-email-track"),
    path("", include(router.urls)),
]
