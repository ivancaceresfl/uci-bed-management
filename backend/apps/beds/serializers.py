from rest_framework import serializers

from apps.beds.choices import BedStatus
from apps.beds.models import Bed, BedStatusLog, normalize_bed_code
from apps.beds.services import allowed_transitions_for, create_bed, update_bed
from apps.waitlist.permissions import WAITLIST_READ_ROLES


class BedReadSerializer(serializers.ModelSerializer):
    allowed_transitions = serializers.SerializerMethodField()
    occupant_severity = serializers.SerializerMethodField()

    class Meta:
        model = Bed
        fields = (
            "id",
            "code",
            "ward",
            "status",
            "is_active",
            "notes",
            "created_at",
            "updated_at",
            "allowed_transitions",
            "occupant_severity",
        )
        read_only_fields = fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if (
            getattr(user, "role", None) not in WAITLIST_READ_ROLES
            or instance.status != BedStatus.OCUPADA
        ):
            data.pop("occupant_severity", None)
        return data

    def get_allowed_transitions(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        return allowed_transitions_for(
            status=obj.status,
            role=getattr(user, "role", None),
            is_active=obj.is_active,
            has_active_patient=getattr(obj, "_has_active_patient", False),
        )

    def get_occupant_severity(self, obj):
        return getattr(obj, "occupant_severity", None)


class BedWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bed
        fields = ("code", "ward", "notes")

    def to_internal_value(self, data):
        forbidden_fields = {"status", "is_active"}.intersection(data)
        if forbidden_fields:
            raise serializers.ValidationError(
                {
                    field: "Este campo solo puede modificarse mediante su acción específica."
                    for field in sorted(forbidden_fields)
                }
            )
        return super().to_internal_value(data)

    def validate_code(self, value):
        normalized = normalize_bed_code(value)
        if not normalized:
            raise serializers.ValidationError("El código es obligatorio.")
        queryset = Bed.objects.filter(code__iexact=normalized)
        if self.instance is not None:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("Ya existe una cama con este código.")
        return normalized

    def validate_ward(self, value):
        ward = value.strip()
        if not ward:
            raise serializers.ValidationError("La sala es obligatoria.")
        return ward

    def create(self, validated_data):
        return create_bed(
            actor=self.context["request"].user,
            data=validated_data,
        )

    def update(self, instance, validated_data):
        return update_bed(
            bed_id=instance.pk,
            data=validated_data,
        )


class BedStatusChangeSerializer(serializers.Serializer):
    to_status = serializers.ChoiceField(choices=BedStatus.choices)
    comment = serializers.CharField(required=False, allow_blank=True, trim_whitespace=True)


class BedStatusLogReadSerializer(serializers.ModelSerializer):
    changed_by_username = serializers.CharField(
        source="changed_by.username",
        read_only=True,
    )

    class Meta:
        model = BedStatusLog
        fields = (
            "id",
            "bed",
            "previous_status",
            "new_status",
            "changed_by",
            "changed_by_username",
            "created_at",
            "comment",
        )
        read_only_fields = fields
