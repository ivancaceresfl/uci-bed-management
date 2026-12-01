from django.urls import path

from apps.nursing.views import (
    MedicationAdministrationView,
    MedicationChecklistView,
    NursingBedView,
    VitalSignsView,
)


urlpatterns = [
    path("beds/<int:bed_id>/", NursingBedView.as_view(), name="nursing-bed"),
    path("vitals/", VitalSignsView.as_view(), name="nursing-vitals"),
    path(
        "medication-checklist/",
        MedicationChecklistView.as_view(),
        name="nursing-medication-checklist",
    ),
    path(
        "administrations/",
        MedicationAdministrationView.as_view(),
        name="nursing-administrations",
    ),
]
