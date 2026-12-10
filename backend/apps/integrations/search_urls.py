from django.urls import path
from apps.integrations.views import GlobalSearchView

urlpatterns = [path("", GlobalSearchView.as_view(), name="global-search")]
