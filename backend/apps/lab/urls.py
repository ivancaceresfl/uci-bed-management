from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.lab.views import LabRequestViewSet, LabTrayView


router = DefaultRouter()
router.register("requests", LabRequestViewSet, basename="lab-request")

urlpatterns = [
    path("", include(router.urls)),
    path("tray/", LabTrayView.as_view(), name="lab-tray"),
]
