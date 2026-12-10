from django.urls import path
from apps.dashboard.views import DashboardLayoutView, DashboardOverviewView

urlpatterns = [
    path("", DashboardOverviewView.as_view(), name="dashboard-overview"),
    path("layout/", DashboardLayoutView.as_view(), name="dashboard-layout"),
]
