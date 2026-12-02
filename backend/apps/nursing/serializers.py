from django.utils import timezone
from rest_framework import serializers

from apps.nursing.choices import DoseStatus, MedicationAdministrationStatus, MedicationShift
from apps.nursing.models import MedicationAdministration, VitalSigns
from apps.nursing.services import (
    record_medication_administration,
    record_vital_signs,
)
from apps.waitlist.models import WaitlistEntry
from apps.waitlist.serializers import waitlist_entry_read_serializer_for_role


class VitalSignsReadSerializer(serializers.ModelSerializer):
    recorded_by_username = serializers.CharField(
        source="recorded_by.username",
        read_only=True,
    )

    class Meta:
        model = VitalSigns
        fields = (
            "id",
            "entry",
            "systolic",
            "diastolic",
            "heart_rate",
            "respiratory_rate",
            "oxygen_saturation",
            "temperature_c",
            "recorded_at",
            "recorded_by",
            "recorded_by_username",
        )
        read_only_fields = fields


class VitalSignsCreateSerializer(serializers.Serializer):
    entry_id = serializers.PrimaryKeyRelatedField(
        source="entry",
        queryset=WaitlistEntry.objects.all(),
    )
    systolic = serializers.IntegerField(min_value=50, max_value=260)
    diastolic = serializers.IntegerField(min_value=30, max_value=160)
    heart_rate = serializers.IntegerField(min_value=20, max_value=250)
    respiratory_rate = serializers.IntegerField(min_value=4, max_value=80)
    oxygen_saturation = serializers.IntegerField(min_value=50, max_value=100)
    temperature_c = serializers.DecimalField(
        max_digits=3,
        decimal_places=1,
        min_value=30,
        max_value=43,
    )

    def validate(self, attrs):
        if attrs["diastolic"] >= attrs["systolic"]:
            raise serializers.ValidationError(
                {"diastolic": "La presión diastólica debe ser menor que la sistólica."}
            )
        return attrs

    def create(self, validated_data):
        entry = validated_data.pop("entry")
        return record_vital_signs(
            actor=self.context["request"].user,
            entry_id=entry.pk,
            data=validated_data,
        )


class AwareDateTimeField(serializers.DateTimeField):
    def enforce_timezone(self, value):
        if timezone.is_naive(value):
            raise serializers.ValidationError(
                "La fecha debe incluir zona horaria.",
                code="invalid",
            )
        return super().enforce_timezone(value)


class MedicationAdministrationReadSerializer(serializers.ModelSerializer):
    drug = serializers.CharField(source="medication_order.drug", read_only=True)
    dose = serializers.CharField(source="medication_order.dose", read_only=True)
    route = serializers.CharField(source="medication_order.route", read_only=True)
    recorded_by_username = serializers.CharField(
        source="recorded_by.username",
        read_only=True,
    )

    class Meta:
        model = MedicationAdministration
        fields = (
            "id",
            "medication_order",
            "drug",
            "dose",
            "route",
            "scheduled_for",
            "recorded_at",
            "status",
            "omit_reason",
            "recorded_by",
            "recorded_by_username",
        )
        read_only_fields = fields


class MedicationAdministrationCreateSerializer(serializers.Serializer):
    medication_order_id = serializers.IntegerField(min_value=1)
    scheduled_for = AwareDateTimeField()
    status = serializers.ChoiceField(
        choices=MedicationAdministrationStatus.choices,
    )
    omit_reason = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=200,
        trim_whitespace=True,
    )

    def create(self, validated_data):
        return record_medication_administration(
            actor=self.context["request"].user,
            medication_order_id=validated_data["medication_order_id"],
            scheduled_for=validated_data["scheduled_for"],
            status=validated_data["status"],
            omit_reason=validated_data.get("omit_reason", ""),
        )


class DoseChecklistItemSerializer(serializers.Serializer):
    medication_order_id = serializers.IntegerField()
    full_name = serializers.CharField()
    bed_id = serializers.IntegerField()
    bed_code = serializers.CharField()
    drug = serializers.CharField()
    dose = serializers.CharField()
    route = serializers.CharField()
    scheduled_for = serializers.DateTimeField()
    status = serializers.ChoiceField(choices=DoseStatus.choices)


class MedicationChecklistReadSerializer(serializers.Serializer):
    shift = serializers.ChoiceField(choices=MedicationShift.choices)
    shift_start = serializers.DateTimeField()
    shift_end = serializers.DateTimeField()
    current_doses = DoseChecklistItemSerializer(many=True)
    overdue_doses = DoseChecklistItemSerializer(many=True)


def nursing_patient_serializer_for_role(role):
    return waitlist_entry_read_serializer_for_role(role)
