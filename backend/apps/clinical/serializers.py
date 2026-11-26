from rest_framework import serializers

from apps.clinical.choices import MedicationRoute
from apps.clinical.models import MedicationOrder
from apps.clinical.models import normalize_route
from apps.clinical.services import create_medication_order, suspend_medication_order
from apps.waitlist.models import WaitlistEntry


class MedicationOrderReadSerializer(serializers.ModelSerializer):
    route_label = serializers.CharField(source="get_route_display", read_only=True)

    class Meta:
        model = MedicationOrder
        fields = (
            "id",
            "entry",
            "drug",
            "dose",
            "route",
            "route_label",
            "frequency_hours",
            "start_at",
            "status",
            "suspend_reason",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class MedicationOrderCreateSerializer(serializers.Serializer):
    entry_id = serializers.PrimaryKeyRelatedField(
        source="entry",
        queryset=WaitlistEntry.objects.all(),
    )
    drug = serializers.CharField(max_length=120, allow_blank=False, trim_whitespace=True)
    dose = serializers.CharField(max_length=100, allow_blank=False, trim_whitespace=True)
    route = serializers.CharField(max_length=20, allow_blank=False, trim_whitespace=True)
    frequency_hours = serializers.IntegerField(min_value=1, max_value=24)
    start_at = serializers.DateTimeField()

    def validate_route(self, value):
        value = normalize_route(value)
        if value not in MedicationRoute.values:
            raise serializers.ValidationError("La vía indicada no es válida.")
        return value

    def create(self, validated_data):
        return create_medication_order(
            actor=self.context["request"].user,
            entry_id=validated_data["entry"].pk,
            drug=validated_data["drug"],
            dose=validated_data["dose"],
            route=validated_data["route"],
            frequency_hours=validated_data["frequency_hours"],
            start_at=validated_data["start_at"],
        )


class MedicationOrderSuspendSerializer(serializers.Serializer):
    reason = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=200,
        trim_whitespace=True,
    )

    def save(self, **kwargs):
        return suspend_medication_order(
            order_id=self.context["order_id"],
            actor=self.context["request"].user,
            reason=self.validated_data["reason"],
        )
