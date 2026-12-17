from django.db import IntegrityError, transaction
from django.db.models import Case, F, IntegerField, OuterRef, Subquery, Value, When, Window
from django.db.models.functions import RowNumber
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.beds.choices import BedStatus
from apps.beds.models import Bed
from apps.beds.services import change_bed_status
from apps.beds.services import transition_bed_status_for_discharge
from apps.core.events import emit_event
from apps.waitlist.choices import (
    DischargeReason,
    Severity,
    WaitlistEventType,
    WaitlistStatus,
)
from apps.waitlist.models import WaitlistEntry, WaitlistLog, normalize_document_number
from apps.waitlist.permissions import WAITLIST_MANAGE_ROLES


SEVERITY_RANK = {
    Severity.CRITICO: 0,
    Severity.URGENTE: 1,
    Severity.ESTABLE: 2,
}


def _validate_manager(actor):
    if getattr(actor, "role", None) not in WAITLIST_MANAGE_ROLES:
        raise PermissionDenied("Su rol no puede modificar la lista de espera.")


def ordered_waitlist(*, status=WaitlistStatus.EN_ESPERA):
    queryset = WaitlistEntry.objects.filter(status=status)
    if status != WaitlistStatus.EN_ESPERA:
        return queryset.order_by("-created_at", "-pk")

    rank = Case(
        *(
            When(severity=severity, then=Value(value))
            for severity, value in SEVERITY_RANK.items()
        ),
        output_field=IntegerField(),
    )
    ordering = (
        F("severity_rank").asc(),
        F("created_at").asc(),
        F("pk").asc(),
    )
    return (
        queryset.annotate(severity_rank=rank)
        .annotate(queue_position=Window(expression=RowNumber(), order_by=ordering))
        .order_by("severity_rank", "created_at", "pk")
    )


def active_inpatient_entries():
    latest_assignment = (
        WaitlistEntry.objects.filter(
            assigned_bed_id=OuterRef("assigned_bed_id"),
            status=WaitlistStatus.ASIGNADO,
        )
        .order_by("-assigned_at", "-pk")
        .values("pk")[:1]
    )
    return (
        WaitlistEntry.objects.filter(
            status=WaitlistStatus.ASIGNADO,
            assigned_bed__status=BedStatus.OCUPADA,
        )
        .annotate(latest_assignment_id=Subquery(latest_assignment))
        .filter(pk=F("latest_assignment_id"))
    )


def has_active_inpatient_on_bed(bed_id):
    return active_inpatient_entries().filter(assigned_bed_id=bed_id).exists()


def lock_active_inpatient_entry(*, entry_id):
    entry = get_object_or_404(
        WaitlistEntry.objects.select_for_update(),
        pk=entry_id,
    )
    if entry.assigned_bed_id is None:
        raise ValidationError(
            {"entry": "El paciente no está internado activamente."}
        )
    get_object_or_404(
        Bed.objects.select_for_update(),
        pk=entry.assigned_bed_id,
    )
    if not active_inpatient_entries().filter(pk=entry.pk).exists():
        raise ValidationError(
            {"entry": "El paciente no está internado activamente."}
        )
    return entry


@transaction.atomic
def register_entry(*, actor, data):
    _validate_manager(actor)
    values = dict(data)
    values["document_number"] = normalize_document_number(
        values["document_number"]
    )
    values["full_name"] = values["full_name"].strip()
    if WaitlistEntry.objects.filter(
        document_number=values["document_number"],
        status=WaitlistStatus.EN_ESPERA,
    ).exists():
        raise ValidationError(
            {"document_number": "Ya existe una entrada en espera con este documento."}
        )

    try:
        entry = WaitlistEntry.objects.create(
            **values,
            status=WaitlistStatus.EN_ESPERA,
        )
    except IntegrityError as error:
        raise ValidationError(
            {"document_number": "Ya existe una entrada en espera con este documento."}
        ) from error

    WaitlistLog.objects.create(
        entry=entry,
        event_type=WaitlistEventType.ALTA,
        changed_by=actor,
        detail=f"Ingreso a la lista de espera. Gravedad inicial: {entry.severity}.",
    )
    if entry.severity == Severity.CRITICO:
        emit_event("waitlist.critical_registered", {})
    else:
        emit_event("waitlist.entry_changed", {})
    return entry


@transaction.atomic
def change_entry_severity(*, entry_id, actor, severity):
    _validate_manager(actor)
    if severity not in Severity.values:
        raise ValidationError({"severity": "La gravedad indicada no es válida."})
    entry = get_object_or_404(
        WaitlistEntry.objects.select_for_update(),
        pk=entry_id,
    )
    if entry.status != WaitlistStatus.EN_ESPERA:
        raise ValidationError({"status": "Solo se puede clasificar una entrada en espera."})

    previous_severity = entry.severity
    entry.severity = severity
    entry.save(update_fields=("severity", "updated_at"))
    WaitlistLog.objects.create(
        entry=entry,
        event_type=WaitlistEventType.CAMBIO_GRAVEDAD,
        changed_by=actor,
        detail=f"Gravedad cambiada de {previous_severity} a {severity}.",
    )
    emit_event("waitlist.entry_changed", {})
    return entry


@transaction.atomic
def assign_entry(*, entry_id, bed_id, actor):
    _validate_manager(actor)

    # Lock the entry before the bed in every assignment to keep lock ordering stable.
    entry = get_object_or_404(
        WaitlistEntry.objects.select_for_update(),
        pk=entry_id,
    )
    if entry.status != WaitlistStatus.EN_ESPERA:
        raise ValidationError({"status": "Solo se puede asignar una entrada en espera."})

    bed = get_object_or_404(Bed.objects.select_for_update(), pk=bed_id)
    if not bed.is_active or bed.status != BedStatus.DISPONIBLE:
        raise ValidationError(
            {"bed_id": "La cama debe estar activa y disponible para asignarla."}
        )

    change_bed_status(
        bed_id=bed.pk,
        actor=actor,
        to_status=BedStatus.OCUPADA,
        comment=f"Asignada desde la lista de espera, entrada {entry.pk}.",
    )

    entry.status = WaitlistStatus.ASIGNADO
    entry.assigned_bed = bed
    entry.assigned_by = actor
    entry.assigned_at = timezone.now()
    entry.save(
        update_fields=(
            "status",
            "assigned_bed",
            "assigned_by",
            "assigned_at",
            "updated_at",
        )
    )
    WaitlistLog.objects.create(
        entry=entry,
        event_type=WaitlistEventType.ASIGNACION,
        changed_by=actor,
        detail=f"Cama {bed.code} asignada.",
    )
    emit_event("waitlist.entry_changed", {})
    return entry


@transaction.atomic
def cancel_entry(*, entry_id, actor, reason):
    _validate_manager(actor)
    if not isinstance(reason, str):
        raise ValidationError({"reason": "El motivo de cancelación es obligatorio."})
    reason = reason.strip()
    if not reason:
        raise ValidationError({"reason": "El motivo de cancelación es obligatorio."})
    if len(reason) > 200:
        raise ValidationError(
            {"reason": "El motivo de cancelación no puede superar 200 caracteres."}
        )

    entry = get_object_or_404(
        WaitlistEntry.objects.select_for_update(),
        pk=entry_id,
    )
    if entry.status != WaitlistStatus.EN_ESPERA:
        raise ValidationError({"status": "Solo se puede cancelar una entrada en espera."})

    entry.status = WaitlistStatus.CANCELADO
    entry.cancel_reason = reason
    entry.save(update_fields=("status", "cancel_reason", "updated_at"))
    WaitlistLog.objects.create(
        entry=entry,
        event_type=WaitlistEventType.CANCELACION,
        changed_by=actor,
        detail=f"Entrada cancelada: {reason}",
    )
    emit_event("waitlist.entry_changed", {})
    return entry


@transaction.atomic
def discharge_entry(*, entry_id, actor, reason):
    if getattr(actor, "role", None) not in (
        UserRole.ADMINISTRADOR,
        UserRole.MEDICO,
        UserRole.ENFERMERIA,
    ):
        raise PermissionDenied("Su rol no puede egresar pacientes.")
    if reason not in DischargeReason.values:
        raise ValidationError({"discharge_reason": "La categoría de egreso no es válida."})

    entry = get_object_or_404(
        WaitlistEntry.objects.select_for_update(),
        pk=entry_id,
    )
    if entry.status != WaitlistStatus.ASIGNADO or entry.assigned_bed_id is None:
        raise ValidationError(
            {"status": "Solo se puede egresar un paciente internado activo."}
        )

    bed = get_object_or_404(
        Bed.objects.select_for_update(),
        pk=entry.assigned_bed_id,
    )
    if not active_inpatient_entries().filter(pk=entry.pk).exists():
        raise ValidationError(
            {"status": "Solo se puede egresar un paciente internado activo."}
        )

    discharge_time = timezone.now()
    transition_bed_status_for_discharge(
        bed_id=bed.pk,
        actor=actor,
        comment=f"Egreso de entrada #{entry.pk}.",
    )
    entry.status = WaitlistStatus.EGRESADO
    entry.discharge_reason = reason
    entry.discharged_at = discharge_time
    entry.discharged_by = actor
    entry.save(
        update_fields=(
            "status",
            "discharge_reason",
            "discharged_at",
            "discharged_by",
            "updated_at",
        )
    )
    WaitlistLog.objects.create(
        entry=entry,
        event_type=WaitlistEventType.EGRESO,
        changed_by=actor,
        detail=f"Egreso registrado. Categoría: {reason}.",
    )
    emit_event(
        "patient.discharged",
        {
            "bed_id": bed.pk,
            "bed_code": bed.code,
            "status": WaitlistStatus.EGRESADO,
        },
    )
    return entry
