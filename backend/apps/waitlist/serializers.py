from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.accounts.choices import UserRole
from apps.beds.models import Bed
from apps.waitlist.choices import DischargeReason, Severity, WaitlistStatus
from apps.waitlist.models import WaitlistEntry, WaitlistLog, normalize_document_number
from apps.waitlist.services import ordered_waitlist, register_entry


class WaitlistQueueFieldsMixin:
    def _get_queue_position(self, obj):
        if obj.status != WaitlistStatus.EN_ESPERA:
            return None

        queue_position = getattr(obj, "queue_position", None)
        if queue_position is not None:
            return queue_position

        if not hasattr(self, "_queue_positions"):
            self._queue_positions = {
                entry_id: position
                for position, entry_id in enumerate(
                    ordered_waitlist().values_list("pk", flat=True),
                    start=1,
                )
            }
        return self._queue_positions.get(obj.pk)

    def get_suggested(self, obj):
        return self._get_queue_position(obj) == 1

    def get_queue_position(self, obj):
        return self._get_queue_position(obj)


class WaitlistEntryReadSerializer(
    WaitlistQueueFieldsMixin,
    serializers.ModelSerializer,
):
    suggested = serializers.SerializerMethodField()

    class Meta:
        model = WaitlistEntry
        fields = (
            "id",
            "full_name",
            "document_number",
            "age",
            "reason",
            "severity",
            "status",
            "assigned_bed",
            "assigned_by",
            "assigned_at",
            "cancel_reason",
            "discharge_reason",
            "discharged_at",
            "discharged_by",
            "created_at",
            "updated_at",
            "suggested",
        )
        read_only_fields = fields


class WaitlistNursingReadSerializer(
    WaitlistQueueFieldsMixin,
    serializers.ModelSerializer,
):
    document_number = serializers.SerializerMethodField()
    suggested = serializers.SerializerMethodField()
    waiting_time_seconds = serializers.SerializerMethodField()
    queue_position = serializers.SerializerMethodField()

    class Meta:
        model = WaitlistEntry
        fields = (
            "id",
            "full_name",
            "document_number",
            "age",
            "reason",
            "severity",
            "status",
            "discharge_reason",
            "discharged_at",
            "suggested",
            "waiting_time_seconds",
            "queue_position",
        )
        read_only_fields = fields

    def get_document_number(self, obj):
        document_number = obj.document_number
        if len(document_number) <= 3:
            return "*" * len(document_number)
        return "*" * (len(document_number) - 3) + document_number[-3:]

    def get_waiting_time_seconds(self, obj):
        if obj.status == WaitlistStatus.ASIGNADO and obj.assigned_at:
            end_time = obj.assigned_at
        elif obj.status == WaitlistStatus.EGRESADO and obj.discharged_at:
            end_time = obj.discharged_at
        elif obj.status == WaitlistStatus.CANCELADO:
            end_time = obj.updated_at
        else:
            end_time = timezone.now()
        return max(0, int((end_time - obj.created_at).total_seconds()))


class WaitlistEntryCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = WaitlistEntry
        fields = ("full_name", "document_number", "age", "reason", "severity")

    def validate_full_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("El nombre es obligatorio.")
        return value

    def validate_document_number(self, value):
        value = normalize_document_number(value)
        if not value:
            raise serializers.ValidationError("El documento es obligatorio.")
        return value

    def validate_reason(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("El motivo es obligatorio.")
        return value

    def create(self, validated_data):
        return register_entry(
            actor=self.context["request"].user,
            data=validated_data,
        )


class WaitlistSeverityChangeSerializer(serializers.Serializer):
    severity = serializers.ChoiceField(choices=Severity.choices)


class WaitlistAssignSerializer(serializers.Serializer):
    bed_id = serializers.PrimaryKeyRelatedField(queryset=Bed.objects.all())


class WaitlistCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=200,
        trim_whitespace=True,
    )


class WaitlistDischargeSerializer(serializers.Serializer):
    discharge_reason = serializers.ChoiceField(choices=DischargeReason.choices)

    def create(self, validated_data):
        from apps.waitlist.services import discharge_entry

        return discharge_entry(
            entry_id=self.context["entry_id"],
            actor=self.context["request"].user,
            reason=validated_data["discharge_reason"],
        )


class WaitlistLogReadSerializer(serializers.ModelSerializer):
    changed_by_username = serializers.CharField(
        source="changed_by.username",
        read_only=True,
    )

    class Meta:
        model = WaitlistLog
        fields = (
            "id",
            "entry",
            "event_type",
            "changed_by",
            "changed_by_username",
            "created_at",
            "detail",
        )
        read_only_fields = fields


def waitlist_entry_read_serializer_for_role(role):
    if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO):
        return WaitlistEntryReadSerializer
    if role == UserRole.ENFERMERIA:
        return WaitlistNursingReadSerializer
    raise PermissionDenied("Su rol no puede consultar la lista de espera.")
