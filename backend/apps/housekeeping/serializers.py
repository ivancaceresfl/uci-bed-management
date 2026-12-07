from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.accounts.choices import UserRole
from apps.housekeeping.choices import BedTaskStatus
from apps.housekeeping.models import BedTask
from apps.housekeeping.services import finish_bed_task, start_bed_task


class BedTaskReadSerializer(serializers.ModelSerializer):
    bed_code = serializers.CharField(source="bed.code", read_only=True)
    ward = serializers.CharField(source="bed.ward", read_only=True)
    task_type_label = serializers.CharField(source="get_task_type_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    requested_by_username = serializers.SerializerMethodField()
    started_by_username = serializers.SerializerMethodField()
    finished_by_username = serializers.SerializerMethodField()
    elapsed_seconds = serializers.SerializerMethodField()

    class Meta:
        model = BedTask
        fields = (
            "id",
            "bed_code",
            "ward",
            "task_type",
            "task_type_label",
            "status",
            "status_label",
            "reason",
            "created_at",
            "started_at",
            "finished_at",
            "elapsed_seconds",
            "requested_by_username",
            "started_by_username",
            "finished_by_username",
        )
        read_only_fields = fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        role = self.context.get("role")
        if (
            instance.task_type == "mantenimiento"
            and role == UserRole.LIMPIEZA
        ):
            data.pop("reason", None)
        if instance.status == BedTaskStatus.PENDIENTE:
            data["requested_by_username"] = (
                instance.requested_by.username
                if instance.requested_by_id
                else "Sistema"
            )
        else:
            data.pop("requested_by_username", None)
        if instance.status not in (
            BedTaskStatus.EN_PROCESO,
            BedTaskStatus.FINALIZADA,
        ):
            data.pop("started_by_username", None)
        if instance.status != BedTaskStatus.FINALIZADA:
            data.pop("finished_by_username", None)
        return data

    def get_requested_by_username(self, obj):
        return obj.requested_by.username if obj.requested_by_id else None

    def get_started_by_username(self, obj):
        return obj.started_by.username if obj.started_by_id else None

    def get_finished_by_username(self, obj):
        return obj.finished_by.username if obj.finished_by_id else None

    def get_elapsed_seconds(self, obj):
        if obj.status == BedTaskStatus.FINALIZADA:
            start = obj.started_at or obj.created_at
            end = obj.finished_at
        elif obj.status == BedTaskStatus.EN_PROCESO:
            start = obj.started_at
            end = self.context.get("now") or timezone.now()
        else:
            start = obj.created_at
            end = self.context.get("now") or timezone.now()
        return max(0, int((end - start).total_seconds()))


class BedTaskStartSerializer(serializers.Serializer):
    def create(self, validated_data):
        return start_bed_task(
            task_id=self.context["task_id"],
            actor=self.context["request"].user,
        )


class BedTaskFinishSerializer(serializers.Serializer):
    requires_maintenance = serializers.BooleanField(
        required=False,
        default=False,
    )

    def create(self, validated_data):
        return finish_bed_task(
            task_id=self.context["task_id"],
            actor=self.context["request"].user,
            requires_maintenance=validated_data["requires_maintenance"],
        )


def bed_task_read_serializer_for_role(role):
    if role in (
        UserRole.ADMINISTRADOR,
        UserRole.LIMPIEZA,
        UserRole.MANTENIMIENTO,
    ):
        return BedTaskReadSerializer
    raise PermissionDenied("Su rol no puede consultar la bandeja de tareas.")
