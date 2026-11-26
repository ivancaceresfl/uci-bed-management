from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.accounts.choices import UserRole
from apps.lab.choices import LabExam, LabPriority, LabRequestStatus
from apps.lab.models import LabRequest
from apps.lab.services import (
    cancel_lab_request,
    create_lab_request,
    mark_lab_result_seen,
    record_lab_result,
    take_lab_sample,
)
from apps.waitlist.models import WaitlistEntry


class LabRequestReadSerializer(serializers.ModelSerializer):
    exam_label = serializers.CharField(source="get_exam_display", read_only=True)
    priority_label = serializers.CharField(source="get_priority_display", read_only=True)
    has_new_result = serializers.SerializerMethodField()
    requested_by_username = serializers.CharField(
        source="requested_by.username",
        read_only=True,
    )
    sampled_by_username = serializers.CharField(
        source="sampled_by.username",
        read_only=True,
    )
    resulted_by_username = serializers.CharField(
        source="resulted_by.username",
        read_only=True,
    )

    class Meta:
        model = LabRequest
        fields = (
            "id",
            "entry",
            "exam",
            "exam_label",
            "priority",
            "priority_label",
            "notes",
            "status",
            "requested_by",
            "requested_by_username",
            "sampled_by",
            "sampled_by_username",
            "sampled_at",
            "result_text",
            "resulted_by",
            "resulted_by_username",
            "resulted_at",
            "result_seen_at",
            "has_new_result",
            "cancel_reason",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_has_new_result(self, obj):
        return (
            obj.status == LabRequestStatus.COMPLETADA
            and obj.result_seen_at is None
        )


class LabRequestNursingReadSerializer(serializers.ModelSerializer):
    exam_label = serializers.CharField(source="get_exam_display", read_only=True)
    priority_label = serializers.CharField(source="get_priority_display", read_only=True)

    class Meta:
        model = LabRequest
        fields = (
            "id",
            "entry",
            "exam",
            "exam_label",
            "priority",
            "priority_label",
            "status",
            "created_at",
            "sampled_at",
        )
        read_only_fields = fields


class LabRequestActionReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabRequest
        fields = (
            "id",
            "entry",
            "exam",
            "priority",
            "status",
            "sampled_at",
            "resulted_at",
            "created_at",
        )
        read_only_fields = fields


class LabRequestResultActionReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabRequest
        fields = ("id", "status", "result_text", "resulted_at")
        read_only_fields = fields


class LabRequestCreateSerializer(serializers.Serializer):
    entry_id = serializers.PrimaryKeyRelatedField(
        source="entry",
        queryset=WaitlistEntry.objects.all(),
    )
    exam = serializers.ChoiceField(choices=LabExam.choices)
    priority = serializers.ChoiceField(
        choices=LabPriority.choices,
        default=LabPriority.RUTINA,
    )
    notes = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=200,
        trim_whitespace=True,
    )

    def create(self, validated_data):
        return create_lab_request(
            actor=self.context["request"].user,
            entry_id=validated_data["entry"].pk,
            exam=validated_data["exam"],
            priority=validated_data["priority"],
            notes=validated_data.get("notes", ""),
        )


class LabRequestResultSerializer(serializers.Serializer):
    result_text = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=2000,
        trim_whitespace=True,
    )

    def save(self, **kwargs):
        return record_lab_result(
            request_id=self.context["request_id"],
            actor=self.context["request"].user,
            result_text=self.validated_data["result_text"],
        )


class LabRequestCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=200,
        trim_whitespace=True,
    )

    def save(self, **kwargs):
        return cancel_lab_request(
            request_id=self.context["request_id"],
            actor=self.context["request"].user,
            reason=self.validated_data["reason"],
        )


class LabTraySerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="entry.full_name", read_only=True)
    age = serializers.IntegerField(source="entry.age", read_only=True)
    bed_code = serializers.CharField(
        source="entry.assigned_bed.code",
        read_only=True,
    )
    exam_label = serializers.CharField(source="get_exam_display", read_only=True)
    priority_label = serializers.CharField(source="get_priority_display", read_only=True)

    class Meta:
        model = LabRequest
        fields = (
            "id",
            "full_name",
            "age",
            "bed_code",
            "exam",
            "exam_label",
            "priority",
            "priority_label",
            "notes",
            "status",
            "created_at",
            "sampled_at",
        )
        read_only_fields = fields


def lab_request_read_serializer_for_role(role):
    if role in (UserRole.ADMINISTRADOR, UserRole.MEDICO):
        return LabRequestReadSerializer
    if role == UserRole.ENFERMERIA:
        return LabRequestNursingReadSerializer
    raise PermissionDenied("Su rol no puede consultar solicitudes de laboratorio.")
