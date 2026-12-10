from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.employees.views import AttendanceViewSet, EmployeeViewSet

router = DefaultRouter()
router.register("attendance", AttendanceViewSet, basename="attendance")
router.register("", EmployeeViewSet, basename="employee")

urlpatterns = [path("", include(router.urls))]
