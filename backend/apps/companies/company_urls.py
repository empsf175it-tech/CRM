from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.companies.views import CompanyViewSet, DepartmentViewSet, TeamViewSet

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="department")
router.register("teams", TeamViewSet, basename="team")
router.register("", CompanyViewSet, basename="company")

urlpatterns = [path("", include(router.urls))]
