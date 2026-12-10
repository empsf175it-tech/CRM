import os
from datetime import datetime
from urllib.parse import urlencode

from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.calendar.models import CalendarEvent, Meeting
from apps.calendar.serializers import CalendarEventSerializer, MeetingSerializer
from apps.core.mixins import TenantScopedMixin


class CalendarEventViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = CalendarEvent.objects.select_related("owner", "customer", "deal", "lead").prefetch_related("attendees").all()
    serializer_class = CalendarEventSerializer
    permission_module = "calendar"
    audit_resource_name_field = "title"
    filterset_fields = ["event_type", "owner", "customer", "deal", "lead"]
    search_fields = ["title", "description", "location"]
    ordering_fields = ["start_time", "end_time"]

    def get_queryset(self):
        qs = super().get_queryset()
        start = self.request.query_params.get("start")
        end = self.request.query_params.get("end")
        if start:
            qs = qs.filter(end_time__gte=start)
        if end:
            qs = qs.filter(start_time__lte=end)
        return qs

    def perform_create(self, serializer):
        if not serializer.validated_data.get("owner"):
            serializer.validated_data["owner"] = self.request.user
        super().perform_create(serializer)


class MeetingViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    queryset = Meeting.objects.select_related("organizer", "customer", "contact", "deal", "lead").prefetch_related("attendees").all()
    serializer_class = MeetingSerializer
    permission_module = "calendar"
    audit_resource_name_field = "title"
    filterset_fields = ["status", "organizer", "customer", "deal", "lead"]
    search_fields = ["title", "agenda", "location", "customer__name"]
    ordering_fields = ["start_time", "created_at"]

    def perform_create(self, serializer):
        if not serializer.validated_data.get("organizer"):
            serializer.validated_data["organizer"] = self.request.user
        meeting = super().perform_create(serializer)
        # Mirror into CalendarEvent automatically
        ev = CalendarEvent.objects.create(
            company=meeting.company,
            branch=meeting.branch,
            created_by=self.request.user,
            updated_by=self.request.user,
            title=meeting.title,
            description=meeting.agenda,
            event_type="meeting",
            start_time=meeting.start_time,
            end_time=meeting.end_time,
            location=meeting.location or meeting.meeting_link,
            color="#06b6d4",
            owner=meeting.organizer,
            lead=meeting.lead,
            customer=meeting.customer,
            deal=meeting.deal,
        )
        meeting.calendar_event = ev
        meeting.save(update_fields=["calendar_event"])


class AvailabilityView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user_id = request.query_params.get("user_id") or str(request.user.id)
        date_str = request.query_params.get("date")
        if date_str:
            try:
                day = datetime.strptime(date_str, "%Y-%m-%d").date()
            except ValueError:
                return Response({"detail": "Invalid date format. Use YYYY-MM-DD."}, status=400)
        else:
            day = timezone.now().date()

        day_start = timezone.make_aware(datetime.combine(day, datetime.min.time()))
        day_end = timezone.make_aware(datetime.combine(day, datetime.max.time()))

        busy = CalendarEvent.objects.filter(
            company=request.user.company,
            owner_id=user_id,
            start_time__lte=day_end,
            end_time__gte=day_start,
        ).values("id", "title", "start_time", "end_time", "event_type")

        return Response({
            "user_id": user_id,
            "date": day.isoformat(),
            "busy_slots": list(busy),
        })


class GoogleCalendarOAuthView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
        redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "").strip()

        from apps.integrations.models import IntegrationConfiguration

        cfg = IntegrationConfiguration.objects.filter(
            company=request.user.company, provider="google_calendar", is_active=True
        ).first()
        if cfg and cfg.config_json.get("client_id"):
            client_id = cfg.config_json["client_id"]
            redirect_uri = cfg.config_json.get("redirect_uri", redirect_uri)

        if not client_id or not redirect_uri:
            return Response(
                {
                    "configured": False,
                    "detail": "Google Calendar OAuth is not configured. Add GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REDIRECT_URI in environment variables or Integration Settings.",
                },
                status=200,
            )

        params = urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "https://www.googleapis.com/auth/calendar.events",
                "access_type": "offline",
                "prompt": "consent",
            }
        )
        return Response({
            "configured": True,
            "auth_url": f"https://accounts.google.com/o/oauth2/v2/auth?{params}",
        })
