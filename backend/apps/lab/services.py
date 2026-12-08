from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.core.events import emit_event
from apps.lab.choices import (
    LabEventType,
    LabExam,
    LabPriority,
    LabRequestStatus,
)
from apps.lab.models import LabRequest, LabRequestLog
from apps.waitlist.services import (
    active_inpatient_entries,
    lock_active_inpatient_entry,
)


LAB_READ_ROLES = frozenset(
    (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)
)
LAB_CREATE_ROLES = frozenset((UserRole.ADMINISTRADOR, UserRole.MEDICO))


def _validate_role(actor, allowed_roles, message):
    if getattr(actor, "role", None) not in allowed_roles:
        raise PermissionDenied(message)


def _validate_request_data(*, exam, priority, notes):
    if exam not in LabExam.values:
        raise ValidationError({"exam": "El examen indicado no es válido."})
    if priority not in LabPriority.values:
        raise ValidationError({"priority": "La prioridad indicada no es válida."})
    if not isinstance(notes, str):
        raise ValidationError({"notes": "Las notas deben ser texto."})
    if len(notes.strip()) > 200:
        raise ValidationError({"notes": "Las notas no pueden superar 200 caracteres."})


def _write_event(*, request, actor, event_type):
    LabRequestLog.objects.create(
        request=request,
        changed_by=actor,
        event_type=event_type,
    )


@transaction.atomic
def create_lab_request(*, actor, entry_id, exam, priority, notes=""):
    _validate_role(
        actor,
        LAB_CREATE_ROLES,
        "Su rol no puede crear solicitudes de laboratorio.",
    )
    _validate_request_data(exam=exam, priority=priority, notes=notes)
    entry = lock_active_inpatient_entry(entry_id=entry_id)
    request = LabRequest.objects.create(
        entry=entry,
        exam=exam,
        priority=priority,
        notes=notes.strip(),
        requested_by=actor,
    )
    _write_event(request=request, actor=actor, event_type=LabEventType.CREADA)
    bed = entry.assigned_bed
    emit_event(
        "lab.request_created",
        {
            "bed_id": entry.assigned_bed_id,
            "bed_code": bed.code,
            "priority": request.priority,
        },
    )
    return request


@transaction.atomic
def take_lab_sample(*, request_id, actor):
    _validate_role(
        actor,
        (UserRole.LABORATORIO,),
        "Solo laboratorio puede registrar la toma de muestra.",
    )
    lab_request = get_object_or_404(
        LabRequest.objects.select_for_update(),
        pk=request_id,
    )
    if lab_request.status != LabRequestStatus.PENDIENTE:
        raise ValidationError(
            {"status": "Solo se puede tomar una muestra de una solicitud pendiente."}
        )
    lock_active_inpatient_entry(entry_id=lab_request.entry_id)

    lab_request.status = LabRequestStatus.MUESTRA_TOMADA
    lab_request.sampled_by = actor
    lab_request.sampled_at = timezone.now()
    lab_request.save(
        update_fields=("status", "sampled_by", "sampled_at", "updated_at")
    )
    _write_event(
        request=lab_request,
        actor=actor,
        event_type=LabEventType.MUESTRA_TOMADA,
    )
    return lab_request


@transaction.atomic
def record_lab_result(*, request_id, actor, result_text):
    _validate_role(
        actor,
        (UserRole.LABORATORIO,),
        "Solo laboratorio puede cargar resultados.",
    )
    if not isinstance(result_text, str):
        raise ValidationError({"result_text": "El resultado es obligatorio."})
    result_text = result_text.strip()
    if not result_text:
        raise ValidationError({"result_text": "El resultado es obligatorio."})
    if len(result_text) > 2000:
        raise ValidationError(
            {"result_text": "El resultado no puede superar 2000 caracteres."}
        )

    lab_request = get_object_or_404(
        LabRequest.objects.select_for_update(),
        pk=request_id,
    )
    if lab_request.status != LabRequestStatus.MUESTRA_TOMADA:
        raise ValidationError(
            {"status": "Solo se puede cargar el resultado de una muestra tomada."}
        )

    lab_request.status = LabRequestStatus.COMPLETADA
    lab_request.result_text = result_text
    lab_request.resulted_by = actor
    lab_request.resulted_at = timezone.now()
    lab_request.save(
        update_fields=(
            "status",
            "result_text",
            "resulted_by",
            "resulted_at",
            "updated_at",
        )
    )
    _write_event(
        request=lab_request,
        actor=actor,
        event_type=LabEventType.RESULTADO_CARGADO,
    )
    bed = lab_request.entry.assigned_bed
    emit_event(
        "lab.result_recorded",
        {
            "bed_id": lab_request.entry.assigned_bed_id,
            "bed_code": bed.code,
        },
    )
    return lab_request


@transaction.atomic
def cancel_lab_request(*, request_id, actor, reason):
    _validate_role(
        actor,
        (UserRole.ADMINISTRADOR, UserRole.MEDICO),
        "Su rol no puede cancelar solicitudes de laboratorio.",
    )
    if not isinstance(reason, str):
        raise ValidationError({"reason": "El motivo de cancelación es obligatorio."})
    reason = reason.strip()
    if not reason:
        raise ValidationError({"reason": "El motivo de cancelación es obligatorio."})
    if len(reason) > 200:
        raise ValidationError(
            {"reason": "El motivo de cancelación no puede superar 200 caracteres."}
        )

    lab_request = get_object_or_404(
        LabRequest.objects.select_for_update(),
        pk=request_id,
    )
    if lab_request.status != LabRequestStatus.PENDIENTE:
        raise ValidationError(
            {"status": "Solo se puede cancelar una solicitud pendiente."}
        )

    lab_request.status = LabRequestStatus.CANCELADA
    lab_request.cancel_reason = reason
    lab_request.save(
        update_fields=("status", "cancel_reason", "updated_at")
    )
    _write_event(request=lab_request, actor=actor, event_type=LabEventType.CANCELADA)
    return lab_request


@transaction.atomic
def mark_lab_result_seen(*, request_id, actor):
    _validate_role(
        actor,
        (UserRole.MEDICO,),
        "Solo el médico puede marcar resultados como vistos.",
    )
    lab_request = get_object_or_404(
        LabRequest.objects.select_for_update(),
        pk=request_id,
    )
    if (
        lab_request.status != LabRequestStatus.COMPLETADA
        or not lab_request.result_text
    ):
        raise ValidationError(
            {"status": "Solo se pueden marcar resultados cargados como vistos."}
        )
    if lab_request.result_seen_at is not None:
        raise ValidationError({"status": "El resultado ya fue marcado como visto."})

    lab_request.result_seen_at = timezone.now()
    lab_request.save(update_fields=("result_seen_at", "updated_at"))
    _write_event(
        request=lab_request,
        actor=actor,
        event_type=LabEventType.MARCADA_VISTA,
    )
    return lab_request


def requests_for_active_inpatients():
    active_entry_ids = active_inpatient_entries().values("pk")
    return LabRequest.objects.filter(entry_id__in=active_entry_ids)
