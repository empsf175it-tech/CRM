import os
import requests
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.communications.models import (
    ChatMessage,
    ChatRoom,
    CommunicationLog,
    EmailLog,
    EmailTemplate,
)
from apps.communications.serializers import (
    ChatMessageSerializer,
    ChatRoomSerializer,
    CommunicationLogSerializer,
    EmailLogSerializer,
    EmailTemplateSerializer,
)
from apps.core.mixins import TenantScopedMixin


class EmailTemplateViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = EmailTemplate.objects.all()
    serializer_class = EmailTemplateSerializer
    permission_module = "communications"
    filterset_fields = ["category", "is_active"]
    search_fields = ["name", "subject"]


class EmailLogViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    queryset = EmailLog.objects.select_related("sender", "template", "lead", "customer").all()
    serializer_class = EmailLogSerializer
    permission_module = "communications"
    filterset_fields = ["status", "lead", "customer", "deal"]
    search_fields = ["to_email", "subject"]


class CommunicationLogViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = CommunicationLog.objects.select_related("created_by", "lead", "customer", "contact", "deal").all()
    serializer_class = CommunicationLogSerializer
    permission_module = "communications"
    audit_resource_name_field = "subject"
    filterset_fields = ["channel", "direction", "lead", "customer", "contact", "deal"]
    search_fields = ["subject", "content", "recipient_address"]


class SendEmailView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        to_email = (request.data.get("to_email") or "").strip()
        subject = (request.data.get("subject") or "").strip()
        body = (request.data.get("body") or "").strip()
        if not to_email or not subject or not body:
            return Response({"detail": "to_email, subject, and body are required."}, status=400)

        company = request.user.company
        email_log = EmailLog.objects.create(
            company=company,
            branch=request.user.branch,
            created_by=request.user,
            updated_by=request.user,
            template_id=request.data.get("template") or None,
            sender=request.user,
            to_email=to_email,
            cc_emails=request.data.get("cc_emails", []),
            subject=subject,
            body=body,
            status="queued",
            lead_id=request.data.get("lead") or None,
            customer_id=request.data.get("customer") or None,
            contact_id=request.data.get("contact") or None,
            deal_id=request.data.get("deal") or None,
        )

        # Build tracking pixel URL for supported HTML clients
        track_url = f"{settings.FRONTEND_URL}/api/communications/track/{email_log.tracking_token}/"
        html_body = f"<div>{body}</div><img src='{track_url}' width='1' height='1' alt='' />"

        try:
            msg = EmailMultiAlternatives(
                subject=subject,
                body=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[to_email],
                cc=email_log.cc_emails or [],
            )
            msg.attach_alternative(html_body, "text/html")
            msg.send(fail_silently=False)
            email_log.status = "sent"
            email_log.save(update_fields=["status"])

            CommunicationLog.objects.create(
                company=company,
                branch=request.user.branch,
                created_by=request.user,
                updated_by=request.user,
                channel="email",
                direction="outbound",
                subject=subject,
                content=body,
                recipient_address=to_email,
                provider_status="sent",
                lead_id=email_log.lead_id,
                customer_id=email_log.customer_id,
                contact_id=email_log.contact_id,
                deal_id=email_log.deal_id,
            )
            return Response(EmailLogSerializer(email_log).data, status=status.HTTP_201_CREATED)
        except Exception as exc:
            email_log.status = "failed"
            email_log.error_message = str(exc)
            email_log.save(update_fields=["status", "error_message"])
            return Response(
                {"detail": f"Email delivery failed: {exc}", "email_log": EmailLogSerializer(email_log).data},
                status=status.HTTP_502_BAD_GATEWAY,
            )


class EmailTrackingPixelView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, token):
        log = EmailLog.objects.filter(tracking_token=token).first()
        if log:
            log.open_count += 1
            if not log.opened_at:
                log.opened_at = timezone.now()
                log.status = "opened"
            log.save(update_fields=["open_count", "opened_at", "status"])
        pixel = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
        return HttpResponse(pixel, content_type="image/gif")


class SendWhatsAppView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        phone = (request.data.get("to_phone") or "").strip()
        message = (request.data.get("message") or "").strip()
        if not phone or not message:
            return Response({"detail": "to_phone and message are required."}, status=400)

        from apps.integrations.models import IntegrationConfiguration

        cfg = IntegrationConfiguration.objects.filter(
            company=request.user.company, provider="whatsapp", is_active=True
        ).first()
        phone_number_id = (
            cfg.config_json.get("phone_number_id") if cfg else os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
        )
        access_token = (
            cfg.get_secret("access_token") if cfg else os.getenv("WHATSAPP_ACCESS_TOKEN", "")
        )
        api_url = (
            cfg.config_json.get("api_url") if cfg else os.getenv("WHATSAPP_API_URL", "https://graph.facebook.com/v20.0")
        )

        if not phone_number_id or not access_token:
            return Response(
                {
                    "configured": False,
                    "detail": "WhatsApp Business API is not configured. Configure WHATSAPP_PHONE_NUMBER_ID and WHATSAPP_ACCESS_TOKEN in Integration Settings or environment variables.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            resp = requests.post(
                f"{api_url.rstrip('/')}/{phone_number_id}/messages",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                },
                json={
                    "messaging_product": "whatsapp",
                    "to": phone,
                    "type": "text",
                    "text": {"body": message},
                },
                timeout=15,
            )
            if resp.status_code >= 400:
                return Response(
                    {"detail": f"WhatsApp API rejected message ({resp.status_code}): {resp.text[:300]}"},
                    status=status.HTTP_502_BAD_GATEWAY,
                )
            data = resp.json()
            ext_id = (data.get("messages") or [{}])[0].get("id", "")
            log = CommunicationLog.objects.create(
                company=request.user.company,
                branch=request.user.branch,
                created_by=request.user,
                updated_by=request.user,
                channel="whatsapp",
                direction="outbound",
                subject="WhatsApp Message",
                content=message,
                recipient_address=phone,
                provider_status="sent",
                external_id=ext_id,
                lead_id=request.data.get("lead") or None,
                customer_id=request.data.get("customer") or None,
            )
            return Response(CommunicationLogSerializer(log).data, status=status.HTTP_201_CREATED)
        except requests.RequestException as exc:
            return Response({"detail": f"WhatsApp API network error: {exc}"}, status=502)


class SendSMSView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        phone = (request.data.get("to_phone") or "").strip()
        message = (request.data.get("message") or "").strip()
        if not phone or not message:
            return Response({"detail": "to_phone and message are required."}, status=400)

        from apps.integrations.models import IntegrationConfiguration

        cfg = IntegrationConfiguration.objects.filter(
            company=request.user.company, provider="twilio_sms", is_active=True
        ).first()
        sid = cfg.config_json.get("account_sid") if cfg else os.getenv("TWILIO_ACCOUNT_SID", "")
        token = cfg.get_secret("auth_token") if cfg else os.getenv("TWILIO_AUTH_TOKEN", "")
        from_num = cfg.config_json.get("from_number") if cfg else os.getenv("TWILIO_FROM_NUMBER", "")

        if not sid or not token or not from_num:
            return Response(
                {
                    "configured": False,
                    "detail": "Twilio SMS integration is not configured. Configure TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_FROM_NUMBER in Integration Settings or environment variables.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            resp = requests.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                auth=(sid, token),
                data={"From": from_num, "To": phone, "Body": message},
                timeout=15,
            )
            if resp.status_code >= 400:
                return Response(
                    {"detail": f"Twilio SMS error ({resp.status_code}): {resp.text[:300]}"},
                    status=status.HTTP_502_BAD_GATEWAY,
                )
            ext_id = resp.json().get("sid", "")
            log = CommunicationLog.objects.create(
                company=request.user.company,
                branch=request.user.branch,
                created_by=request.user,
                updated_by=request.user,
                channel="sms",
                direction="outbound",
                subject="SMS Message",
                content=message,
                recipient_address=phone,
                provider_status="sent",
                external_id=ext_id,
                lead_id=request.data.get("lead") or None,
                customer_id=request.data.get("customer") or None,
            )
            return Response(CommunicationLogSerializer(log).data, status=status.HTTP_201_CREATED)
        except requests.RequestException as exc:
            return Response({"detail": f"Twilio SMS network error: {exc}"}, status=502)


class ChatRoomViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = ChatRoom.objects.prefetch_related("members", "messages").all()
    serializer_class = ChatRoomSerializer
    permission_module = "communications"

    def perform_create(self, serializer):
        room = super().perform_create(serializer)
        room.members.add(self.request.user)

    @action(detail=True, methods=["get", "post"])
    def messages(self, request, pk=None):
        room = self.get_object()
        if request.method == "POST":
            content = (request.data.get("content") or "").strip()
            if not content:
                return Response({"detail": "Message content is required."}, status=400)
            msg = ChatMessage.objects.create(
                company=room.company,
                branch=request.user.branch,
                created_by=request.user,
                updated_by=request.user,
                room=room,
                sender=request.user,
                content=content,
            )
            payload = ChatMessageSerializer(msg).data
            try:
                layer = get_channel_layer()
                if layer:
                    async_to_sync(layer.group_send)(
                        f"chat_{room.id}",
                        {"type": "chat_message", "payload": payload},
                    )
            except Exception:
                pass
            return Response(payload, status=status.HTTP_201_CREATED)

        msgs = room.messages.select_related("sender").order_by("created_at")[:100]
        return Response(ChatMessageSerializer(msgs, many=True).data)
