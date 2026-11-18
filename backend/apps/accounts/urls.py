from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.accounts.views import RoleListAPIView, UserViewSet

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")

urlpatterns = [
    path("roles/", RoleListAPIView.as_view(), name="roles"),
    path("", include(router.urls)),
]
