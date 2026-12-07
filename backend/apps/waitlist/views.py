from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import MethodNotAllowed, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.choices import UserRole
from apps.waitlist.choices import WaitlistStatus
from apps.waitlist.models import WaitlistEntry
from apps.waitlist.permissions import (
    CanDischargeWaitlist,
    CanManageWaitlist,
    HasWaitlistReadAccess,
    IsWaitlistAdministrator,
)
from apps.waitlist.serializers import (
    WaitlistAssignSerializer,
    WaitlistCancelSerializer,
    WaitlistEntryCreateSerializer,
    WaitlistEntryReadSerializer,
    WaitlistDischargeSerializer,
    WaitlistLogReadSerializer,
    WaitlistNursingReadSerializer,
    WaitlistSeverityChangeSerializer,
    waitlist_entry_read_serializer_for_role,
)
from apps.waitlist.services import (
    assign_entry,
    cancel_entry,
    change_entry_severity,
    ordered_waitlist,
)


class WaitlistEntryViewSet(viewsets.GenericViewSet):
    queryset = WaitlistEntry.objects.all()
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "post", "head", "options")

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            permission_classes = (IsAuthenticated, HasWaitlistReadAccess)
        elif self.action == "history":
            permission_classes = (IsAuthenticated, IsWaitlistAdministrator)
        elif self.action == "discharge":
            permission_classes = (IsAuthenticated, CanDischargeWaitlist)
        elif self.action in (
            "create",
            "change_severity",
            "assign",
            "cancel",
        ):
            permission_classes = (IsAuthenticated, CanManageWaitlist)
        else:
            permission_classes = (IsAuthenticated,)
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        if self.action != "list":
            return WaitlistEntry.objects.all()

        status_filter = self.request.query_params.get(
            "status",
            WaitlistStatus.EN_ESPERA,
        )
        if status_filter not in WaitlistStatus.values:
            raise ValidationError({"status": "El estado indicado no es válido."})
        return ordered_waitlist(status=status_filter)

    def get_serializer_class(self):
        if self.action == "create":
            return WaitlistEntryCreateSerializer
        if self.action == "change_severity":
            return WaitlistSeverityChangeSerializer
        if self.action == "assign":
            return WaitlistAssignSerializer
        if self.action == "cancel":
            return WaitlistCancelSerializer
        if self.action == "discharge":
            return WaitlistDischargeSerializer
        if self.action == "history":
            return WaitlistLogReadSerializer
        if self.action in ("list", "retrieve"):
            return self.get_entry_read_serializer_class()
        return WaitlistEntryReadSerializer

    def get_entry_read_serializer_class(self):
        role = getattr(self.request.user, "role", None)
        return waitlist_entry_read_serializer_for_role(role)

    def serialize_entry(self, entry):
        serializer_class = self.get_entry_read_serializer_class()
        return serializer_class(
            entry,
            context=self.get_serializer_context(),
        ).data

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = serializer.save()
        return Response(
            self.serialize_entry(entry),
            status=status.HTTP_201_CREATED,
        )

    def list(self, request, *args, **kwargs):
        entries = self.get_queryset()
        serializer_class = self.get_entry_read_serializer_class()
        return Response(
            serializer_class(
                entries,
                many=True,
                context=self.get_serializer_context(),
            ).data
        )

    def retrieve(self, request, *args, **kwargs):
        entry = self.get_object()
        return Response(self.serialize_entry(entry))

    def update(self, request, *args, **kwargs):
        raise MethodNotAllowed("PUT")

    def partial_update(self, request, *args, **kwargs):
        raise MethodNotAllowed("PATCH")

    def destroy(self, request, *args, **kwargs):
        raise MethodNotAllowed("DELETE")

    @action(detail=True, methods=("post",), url_path="change-severity")
    def change_severity(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = change_entry_severity(
            entry_id=pk,
            actor=request.user,
            severity=serializer.validated_data["severity"],
        )
        return Response(self.serialize_entry(entry))

    @action(detail=True, methods=("post",), url_path="assign")
    def assign(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = assign_entry(
            entry_id=pk,
            bed_id=serializer.validated_data["bed_id"].pk,
            actor=request.user,
        )
        return Response(self.serialize_entry(entry))

    @action(detail=True, methods=("post",), url_path="cancel")
    def cancel(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = cancel_entry(
            entry_id=pk,
            actor=request.user,
            reason=serializer.validated_data["reason"],
        )
        return Response(self.serialize_entry(entry))

    @action(detail=True, methods=("post",), url_path="discharge")
    def discharge(self, request, pk=None):
        serializer = self.get_serializer(
            data=request.data,
            context={**self.get_serializer_context(), "entry_id": pk},
        )
        serializer.is_valid(raise_exception=True)
        entry = serializer.save()
        return Response(self.serialize_entry(entry))

    @action(detail=True, methods=("get",), url_path="history")
    def history(self, request, pk=None):
        entry = self.get_object()
        logs = entry.logs.select_related("changed_by").all()
        return Response(WaitlistLogReadSerializer(logs, many=True).data)
