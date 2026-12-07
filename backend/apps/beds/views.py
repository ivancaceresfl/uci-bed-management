from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import MethodNotAllowed, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.choices import UserRole
from apps.accounts.permissions import IsAdministrator
from apps.beds.models import Bed
from apps.beds.serializers import (
    BedReadSerializer,
    BedStatusChangeSerializer,
    BedStatusLogReadSerializer,
    BedWriteSerializer,
)
from apps.beds.services import (
    activate_bed,
    change_bed_status,
    deactivate_bed,
)


class BedViewSet(viewsets.ModelViewSet):
    queryset = Bed.objects.all()
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "post", "put", "patch", "head", "options")

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "deactivate", "activate"):
            permission_classes = (IsAuthenticated, IsAdministrator)
        elif self.action == "history":
            permission_classes = (IsAuthenticated, IsAdministrator)
        else:
            permission_classes = (IsAuthenticated,)
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        from django.db.models import Exists, OuterRef

        from apps.waitlist.services import active_inpatient_entries

        active_entries_on_bed = active_inpatient_entries().filter(
            assigned_bed_id=OuterRef("pk")
        )
        queryset = Bed.objects.annotate(
            _has_active_patient=Exists(active_entries_on_bed)
        )
        if self.request.user.role in (
            UserRole.ADMINISTRADOR,
            UserRole.MEDICO,
            UserRole.ENFERMERIA,
        ):
            from django.db.models import Subquery

            active_assignment = (
                active_entries_on_bed
                .order_by("-assigned_at", "-pk")
                .values("severity")[:1]
            )
            queryset = queryset.annotate(
                occupant_severity=Subquery(active_assignment)
            )
        if self.request.user.role != UserRole.ADMINISTRADOR:
            return queryset.filter(is_active=True)

        active_filter = self.request.query_params.get("is_active")
        if active_filter is None:
            return queryset
        if active_filter.lower() not in ("true", "false"):
            raise ValidationError(
                {"is_active": "Use true o false para filtrar por activación."}
            )
        return queryset.filter(is_active=(active_filter.lower() == "true"))

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return BedWriteSerializer
        if self.action == "change_status":
            return BedStatusChangeSerializer
        if self.action == "history":
            return BedStatusLogReadSerializer
        return BedReadSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        bed = serializer.save()
        response_data = BedReadSerializer(bed, context=self.get_serializer_context()).data
        return Response(response_data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        bed = serializer.save()
        return Response(
            BedReadSerializer(bed, context=self.get_serializer_context()).data
        )

    def destroy(self, request, *args, **kwargs):
        raise MethodNotAllowed("DELETE")

    @action(detail=True, methods=("post",), url_path="change-status")
    def change_status(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.get_object()
        bed = change_bed_status(
            bed_id=pk,
            actor=request.user,
            to_status=serializer.validated_data["to_status"],
            comment=serializer.validated_data.get("comment", ""),
        )
        return Response(BedReadSerializer(bed, context=self.get_serializer_context()).data)

    @action(detail=True, methods=("post",), url_path="deactivate")
    def deactivate(self, request, pk=None):
        self.get_object()
        bed = deactivate_bed(bed_id=pk, actor=request.user)
        return Response(BedReadSerializer(bed, context=self.get_serializer_context()).data)

    @action(detail=True, methods=("post",), url_path="activate")
    def activate(self, request, pk=None):
        self.get_object()
        bed = activate_bed(bed_id=pk, actor=request.user)
        return Response(BedReadSerializer(bed, context=self.get_serializer_context()).data)

    @action(detail=True, methods=("get",), url_path="history")
    def history(self, request, pk=None):
        bed = self.get_object()
        logs = bed.status_logs.select_related("changed_by").all()
        return Response(BedStatusLogReadSerializer(logs, many=True).data)
