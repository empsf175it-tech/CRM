from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.support.views import KnowledgeBaseViewSet, SupportTicketViewSet

router = DefaultRouter()
router.register("kb", KnowledgeBaseViewSet, basename="kb-article")
router.register("", SupportTicketViewSet, basename="support-ticket")

urlpatterns = [path("", include(router.urls))]
