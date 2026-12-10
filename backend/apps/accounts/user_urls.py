from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.accounts.views import RoleViewSet, UserViewSet

router = DefaultRouter()
router.register("roles", RoleViewSet, basename="role")
router.register("", UserViewSet, basename="user")

urlpatterns = [path("", include(router.urls))]
