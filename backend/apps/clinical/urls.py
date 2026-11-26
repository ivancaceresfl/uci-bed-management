from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.clinical.views import MedicationOrderViewSet, PatientClinicalBedView


router = DefaultRouter()
router.register("orders", MedicationOrderViewSet, basename="clinical-order")

urlpatterns = [
    path("", include(router.urls)),
    path("beds/<int:bed_id>/", PatientClinicalBedView.as_view(), name="clinical-bed"),
]
