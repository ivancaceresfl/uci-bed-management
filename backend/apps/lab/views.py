from django.db.models import Case, IntegerField, Value, When
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import MethodNotAllowed
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.choices import UserRole
from apps.lab.choices import LabPriority, LabRequestStatus
from apps.lab.models import LabRequest
from apps.lab.permissions import (
    CanCreateLabRequests,
    CanReadLabRequests,
    IsDoctor,
    IsLaboratory,
)
from apps.lab.serializers import (
    LabRequestActionReadSerializer,
    LabRequestCancelSerializer,
    LabRequestCreateSerializer,
    LabRequestResultActionReadSerializer,
    LabRequestResultSerializer,
    LabTraySerializer,
    lab_request_read_serializer_for_role,
)
from apps.lab.services import (
    cancel_lab_request,
    mark_lab_result_seen,
    requests_for_active_inpatients,
    take_lab_sample,
)
from apps.waitlist.services import active_inpatient_entries


class LabRequestViewSet(viewsets.GenericViewSet):
    queryset = LabRequest.objects.all()
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "post", "head", "options")

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            classes = (IsAuthenticated, CanReadLabRequests)
        elif self.action == "create":
            classes = (IsAuthenticated, CanCreateLabRequests)
        elif self.action in ("take_sample", "result"):
            classes = (IsAuthenticated, IsLaboratory)
        elif self.action == "cancel":
            classes = (IsAuthenticated, CanCreateLabRequests)
        elif self.action == "mark_seen":
            classes = (IsAuthenticated, IsDoctor)
        else:
            classes = (IsAuthenticated,)
        return [permission() for permission in classes]

    def get_queryset(self):
        queryset = LabRequest.objects.select_related(
            "entry",
            "requested_by",
            "sampled_by",
            "resulted_by",
        )
        if getattr(self.request.user, "role", None) == UserRole.ENFERMERIA:
            queryset = queryset.filter(
                entry_id__in=active_inpatient_entries().values("pk")
            )
        entry_id = self.request.query_params.get("entry_id")
        if entry_id:
            queryset = queryset.filter(entry_id=entry_id)
        return queryset

    def get_serializer_class(self):
        if self.action == "create":
            return LabRequestCreateSerializer
        if self.action == "result":
            return LabRequestResultSerializer
        if self.action == "cancel":
            return LabRequestCancelSerializer
        if self.action in ("take_sample", "mark_seen"):
            return LabRequestActionReadSerializer
        try:
            return lab_request_read_serializer_for_role(
                getattr(self.request.user, "role", None)
            )
        except PermissionDenied:
            if self.action == "metadata":
                return LabRequestActionReadSerializer
            raise

    def _serialize_result(self, lab_request):
        role = getattr(self.request.user, "role", None)
        if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO):
            serializer_class = lab_request_read_serializer_for_role(role)
        else:
            serializer_class = LabRequestActionReadSerializer
        return serializer_class(
            lab_request,
            context=self.get_serializer_context(),
        ).data

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lab_request = serializer.save()
        return Response(
            self._serialize_result(lab_request),
            status=status.HTTP_201_CREATED,
        )

    def list(self, request, *args, **kwargs):
        serializer_class = lab_request_read_serializer_for_role(
            getattr(request.user, "role", None)
        )
        return Response(
            serializer_class(
                self.get_queryset(),
                many=True,
                context=self.get_serializer_context(),
            ).data
        )

    def retrieve(self, request, *args, **kwargs):
        return Response(self._serialize_result(self.get_object()))

    def update(self, request, *args, **kwargs):
        raise MethodNotAllowed("PUT")

    def partial_update(self, request, *args, **kwargs):
        raise MethodNotAllowed("PATCH")

    def destroy(self, request, *args, **kwargs):
        raise MethodNotAllowed("DELETE")

    @action(detail=True, methods=("post",), url_path="take-sample")
    def take_sample(self, request, pk=None):
        lab_request = take_lab_sample(
            request_id=self.get_object().pk,
            actor=request.user,
        )
        return Response(self._serialize_result(lab_request))

    @action(detail=True, methods=("post",), url_path="result")
    def result(self, request, pk=None):
        lab_request = self.get_object()
        serializer = self.get_serializer(
            data=request.data,
            context={**self.get_serializer_context(), "request_id": lab_request.pk},
        )
        serializer.is_valid(raise_exception=True)
        lab_request = serializer.save()
        return Response(LabRequestResultActionReadSerializer(lab_request).data)

    @action(detail=True, methods=("post",), url_path="cancel")
    def cancel(self, request, pk=None):
        lab_request = self.get_object()
        serializer = self.get_serializer(
            data=request.data,
            context={**self.get_serializer_context(), "request_id": lab_request.pk},
        )
        serializer.is_valid(raise_exception=True)
        lab_request = serializer.save()
        return Response(self._serialize_result(lab_request))

    @action(detail=True, methods=("post",), url_path="mark-seen")
    def mark_seen(self, request, pk=None):
        lab_request = mark_lab_result_seen(
            request_id=self.get_object().pk,
            actor=request.user,
        )
        return Response(self._serialize_result(lab_request))


class LabTrayView(APIView):
    permission_classes = (IsAuthenticated, IsLaboratory)

    def get(self, request):
        requests = (
            requests_for_active_inpatients()
            .filter(
                status__in=(
                    LabRequestStatus.PENDIENTE,
                    LabRequestStatus.MUESTRA_TOMADA,
                )
            )
            .select_related("entry", "entry__assigned_bed")
            .annotate(
                priority_rank=Case(
                    When(priority=LabPriority.URGENTE, then=Value(0)),
                    default=Value(1),
                    output_field=IntegerField(),
                )
            )
            .order_by("priority_rank", "created_at", "pk")
        )
        return Response(LabTraySerializer(requests, many=True).data)
