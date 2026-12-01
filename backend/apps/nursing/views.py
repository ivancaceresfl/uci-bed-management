from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.nursing.models import MedicationAdministration, VitalSigns
from apps.nursing.permissions import CanReadNursingData, CanRecordNursingData
from apps.nursing.serializers import (
    MedicationAdministrationCreateSerializer,
    MedicationAdministrationReadSerializer,
    MedicationChecklistReadSerializer,
    VitalSignsCreateSerializer,
    VitalSignsReadSerializer,
    nursing_patient_serializer_for_role,
)
from apps.nursing.services import get_medication_checklist
from apps.waitlist.services import active_inpatient_entries


class NursingBedView(APIView):
    permission_classes = (IsAuthenticated, CanReadNursingData)

    def get(self, request, bed_id):
        entry = get_object_or_404(
            active_inpatient_entries().select_related("assigned_bed"),
            assigned_bed_id=bed_id,
        )
        vital_signs = list(
            VitalSigns.objects.filter(entry=entry)
            .select_related("recorded_by")
            .order_by("-recorded_at", "-pk")
        )
        administrations = MedicationAdministration.objects.filter(
            medication_order__entry=entry,
        ).select_related(
            "medication_order",
            "recorded_by",
        ).order_by("-scheduled_for", "-pk")
        patient_serializer = nursing_patient_serializer_for_role(
            getattr(request.user, "role", None)
        )
        return Response(
            {
                "patient": patient_serializer(
                    entry,
                    context={"request": request},
                ).data,
                "bed": {
                    "id": entry.assigned_bed_id,
                    "code": entry.assigned_bed.code,
                    "ward": entry.assigned_bed.ward,
                },
                "latest_vital_signs": (
                    VitalSignsReadSerializer(vital_signs[0]).data
                    if vital_signs
                    else None
                ),
                "vital_signs": VitalSignsReadSerializer(
                    vital_signs,
                    many=True,
                    context={"request": request},
                ).data,
                "medication_administrations": MedicationAdministrationReadSerializer(
                    administrations,
                    many=True,
                    context={"request": request},
                ).data,
            }
        )


class VitalSignsView(APIView):
    permission_classes = (IsAuthenticated, CanRecordNursingData)

    def post(self, request):
        serializer = VitalSignsCreateSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        vital_signs = serializer.save()
        return Response(
            VitalSignsReadSerializer(vital_signs).data,
            status=status.HTTP_201_CREATED,
        )


class MedicationChecklistView(APIView):
    permission_classes = (IsAuthenticated, CanReadNursingData)

    def get(self, request):
        serializer = MedicationChecklistReadSerializer(
            get_medication_checklist()
        )
        return Response(serializer.data)


class MedicationAdministrationView(APIView):
    permission_classes = (IsAuthenticated, CanRecordNursingData)

    def post(self, request):
        serializer = MedicationAdministrationCreateSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        administration = serializer.save()
        return Response(
            MedicationAdministrationReadSerializer(administration).data,
            status=status.HTTP_201_CREATED,
        )
