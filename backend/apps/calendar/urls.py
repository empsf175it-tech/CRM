from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.calendar.views import (
    AvailabilityView,
    CalendarEventViewSet,
    GoogleCalendarOAuthView,
    MeetingViewSet,
)

router = DefaultRouter()
router.register("events", CalendarEventViewSet, basename="calendar-event")
router.register("meetings", MeetingViewSet, basename="meeting")

urlpatterns = [
    path("availability/", AvailabilityView.as_view(), name="calendar-availability"),
    path("google/oauth/", GoogleCalendarOAuthView.as_view(), name="calendar-google-oauth"),
    path("", include(router.urls)),
]
