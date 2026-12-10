from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Sum
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import get_client_ip
from apps.core.mixins import TenantScopedMixin
from apps.marketing.models import (
    CampaignAudience,
    EmailSequence,
    LandingPage,
    MarketingCampaign,
    WebForm,
    WebFormSubmission,
)
from apps.marketing.serializers import (
    CampaignAudienceSerializer,
    EmailSequenceSerializer,
    LandingPageSerializer,
    MarketingCampaignSerializer,
    WebFormSerializer,
    WebFormSubmissionSerializer,
)


class CampaignAudienceViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = CampaignAudience.objects.all()
    serializer_class = CampaignAudienceSerializer
    permission_module = "marketing"

    def perform_create(self, serializer):
        aud = super().perform_create(serializer)
        aud.estimated_size = len(aud.compute_recipients())
        aud.save(update_fields=["estimated_size"])

    def perform_update(self, serializer):
        aud = super().perform_update(serializer)
        aud.estimated_size = len(aud.compute_recipients())
        aud.save(update_fields=["estimated_size"])

    @action(detail=True, methods=["get"])
    def preview(self, request, pk=None):
        aud = self.get_object()
        emails = aud.compute_recipients()
        return Response({"count": len(emails), "sample_emails": emails[:50]})


class MarketingCampaignViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = MarketingCampaign.objects.select_related("audience").all()
    serializer_class = MarketingCampaignSerializer
    permission_module = "marketing"
    filterset_fields = ["status", "channel"]
    search_fields = ["name", "subject_line"]
    ordering_fields = ["created_at", "scheduled_at", "budget", "revenue_generated"]

    @action(detail=True, methods=["post"])
    def launch(self, request, pk=None):
        campaign = self.get_object()
        recipients = campaign.audience.compute_recipients() if campaign.audience else []
        sent = 0
        if campaign.channel in ("email", "newsletter", "drip_sequence") and recipients:
            for recipient_email in recipients[:200]:
                try:
                    send_mail(
                        subject=campaign.subject_line or campaign.name,
                        message=campaign.content_html or campaign.name,
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[recipient_email],
                        fail_silently=False,
                    )
                    sent += 1
                except Exception:
                    continue

        campaign.status = "active"
        campaign.launched_at = timezone.now()
        campaign.sent_count += sent
        campaign.delivered_count += sent
        campaign.save(update_fields=["status", "launched_at", "sent_count", "delivered_count", "updated_at"])
        return Response({
            "detail": f"Campaign launched. Dispatched {sent} messages.",
            "sent": sent,
            "campaign": MarketingCampaignSerializer(campaign).data,
        })

    @action(detail=False, methods=["get"])
    def analytics(self, request):
        qs = self.get_queryset()
        totals = qs.aggregate(
            total_budget=Sum("budget"),
            total_spent=Sum("spent"),
            total_revenue=Sum("revenue_generated"),
            total_sent=Sum("sent_count"),
            total_opens=Sum("open_count"),
            total_clicks=Sum("click_count"),
            total_conversions=Sum("conversion_count"),
        )
        return Response({
            "campaigns_count": qs.count(),
            "active_count": qs.filter(status="active").count(),
            "total_budget": float(totals["total_budget"] or 0),
            "total_spent": float(totals["total_spent"] or 0),
            "total_revenue": float(totals["total_revenue"] or 0),
            "total_sent": totals["total_sent"] or 0,
            "total_opens": totals["total_opens"] or 0,
            "total_clicks": totals["total_clicks"] or 0,
            "total_conversions": totals["total_conversions"] or 0,
        })


class EmailSequenceViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = EmailSequence.objects.all()
    serializer_class = EmailSequenceSerializer
    permission_module = "marketing"


class LandingPageViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = LandingPage.objects.select_related("campaign").all()
    serializer_class = LandingPageSerializer
    permission_module = "marketing"
    audit_resource_name_field = "title"


class WebFormViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = WebForm.objects.all()
    serializer_class = WebFormSerializer
    permission_module = "marketing"

    @action(detail=True, methods=["get"])
    def submissions(self, request, pk=None):
        form = self.get_object()
        subs = form.submissions.order_by("-created_at")[:100]
        return Response(WebFormSubmissionSerializer(subs, many=True).data)


class PublicWebFormSubmitView(APIView):
    """Public lead-capture endpoint for CRM Web Forms."""

    permission_classes = [AllowAny]
    throttle_scope = "webform"

    def post(self, request, slug):
        form = WebForm.objects.filter(slug=slug, is_active=True).select_related("company").first()
        if not form:
            return Response({"detail": "Form not found or inactive."}, status=404)

        payload = dict(request.data)
        first_name = str(payload.get("first_name") or payload.get("name") or "Web Lead").strip()
        last_name = str(payload.get("last_name") or "").strip()
        email = str(payload.get("email") or "").strip()
        phone = str(payload.get("phone") or "").strip()
        company_name = str(payload.get("company") or payload.get("company_name") or "").strip()

        from apps.automation.engine import trigger_automations
        from apps.leads.models import Lead
        from apps.leads.services import assign_lead_automatically

        lead = Lead(
            company=form.company,
            branch=form.branch,
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            company_name=company_name,
            source=form.default_lead_source,
            status="new",
            notes=f"Captured via Web Form '{form.name}'",
            custom_data=payload,
        )
        lead.score = lead.calculate_score()
        assign_lead_automatically(lead)
        lead.save()

        WebFormSubmission.objects.create(
            company=form.company,
            branch=form.branch,
            form=form,
            payload=payload,
            created_lead=lead,
            source_ip=get_client_ip(request),
        )
        form.submissions_count += 1
        form.save(update_fields=["submissions_count"])

        trigger_automations("lead_created", lead)
        return Response(
            {"detail": form.success_message, "lead_id": str(lead.id)},
            status=status.HTTP_201_CREATED,
        )
