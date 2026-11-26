from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import MethodNotAllowed, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.choices import UserRole
from apps.clinical.models import MedicationOrder
from apps.clinical.permissions import CanManageClinicalData, CanReadClinicalData
from apps.clinical.serializers import (
    MedicationOrderCreateSerializer,
    MedicationOrderReadSerializer,
    MedicationOrderSuspendSerializer,
)
from apps.clinical.services import get_active_patient_by_bed
from apps.lab.choices import LabRequestStatus
from apps.lab.models import LabRequest
from apps.lab.serializers import (
    LabRequestReadSerializer,
    LabRequestNursingReadSerializer,
)
from apps.waitlist.serializers import waitlist_entry_read_serializer_for_role
from apps.waitlist.services import active_inpatient_entries


class MedicationOrderViewSet(viewsets.GenericViewSet):
    queryset = MedicationOrder.objects.all()
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "post", "head", "options")

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            classes = (IsAuthenticated, CanReadClinicalData)
        elif self.action in ("create", "suspend"):
            classes = (IsAuthenticated, CanManageClinicalData)
        else:
            classes = (IsAuthenticated, CanManageClinicalData)
        return [permission() for permission in classes]

    def get_queryset(self):
        queryset = MedicationOrder.objects.select_related("entry")
        role = getattr(self.request.user, "role", None)
        if role == UserRole.ENFERMERIA:
            queryset = queryset.filter(
                entry_id__in=active_inpatient_entries().values("pk")
            )
        entry_id = self.request.query_params.get("entry_id")
        if entry_id:
            queryset = queryset.filter(entry_id=entry_id)
        return queryset

    def get_serializer_class(self):
        if self.action == "create":
            return MedicationOrderCreateSerializer
        if self.action == "suspend":
            return MedicationOrderSuspendSerializer
        role = getattr(self.request.user, "role", None)
        if role in (
            UserRole.ADMINISTRADOR,
            UserRole.MEDICO,
            UserRole.ENFERMERIA,
        ):
            return MedicationOrderReadSerializer
        raise PermissionDenied("Su rol no puede consultar indicaciones médicas.")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        return Response(
            MedicationOrderReadSerializer(order).data,
            status=status.HTTP_201_CREATED,
        )

    def list(self, request, *args, **kwargs):
        return Response(
            MedicationOrderReadSerializer(
                self.get_queryset(),
                many=True,
                context=self.get_serializer_context(),
            ).data
        )

    def retrieve(self, request, *args, **kwargs):
        order = self.get_object()
        return Response(
            MedicationOrderReadSerializer(
                order,
                context=self.get_serializer_context(),
            ).data
        )

    def update(self, request, *args, **kwargs):
        raise MethodNotAllowed("PUT")

    def partial_update(self, request, *args, **kwargs):
        raise MethodNotAllowed("PATCH")

    def destroy(self, request, *args, **kwargs):
        raise MethodNotAllowed("DELETE")

    @action(detail=True, methods=("post",), url_path="suspend")
    def suspend(self, request, pk=None):
        order = self.get_object()
        serializer = self.get_serializer(
            data=request.data,
            context={**self.get_serializer_context(), "order_id": order.pk},
        )
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        return Response(
            MedicationOrderReadSerializer(
                order,
                context=self.get_serializer_context(),
            ).data
        )


class PatientClinicalBedView(APIView):
    permission_classes = (IsAuthenticated, CanReadClinicalData)

    def get(self, request, bed_id):
        entry = get_active_patient_by_bed(bed_id=bed_id)
        role = getattr(request.user, "role", None)
        patient_serializer_class = waitlist_entry_read_serializer_for_role(role)
        order_serializer_class = MedicationOrderReadSerializer
        lab_serializer_class = (
            LabRequestNursingReadSerializer
            if role == UserRole.ENFERMERIA
            else LabRequestReadSerializer
        )

        orders = MedicationOrder.objects.filter(entry=entry).order_by(
            "-created_at",
            "-pk",
        )
        lab_requests = LabRequest.objects.filter(entry=entry).order_by(
            "-created_at",
            "-pk",
        )
        data = {
            "patient": patient_serializer_class(
                entry,
                context={"request": request},
            ).data,
            "medication_orders": order_serializer_class(
                orders,
                many=True,
                context={"request": request},
            ).data,
            "lab_requests": lab_serializer_class(
                lab_requests,
                many=True,
                context={"request": request},
            ).data,
        }
        if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO):
            data["unseen_results_count"] = lab_requests.filter(
                status=LabRequestStatus.COMPLETADA,
                result_seen_at__isnull=True,
            ).count()
        return Response(data)
