import re

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.beds.choices import BedStatus
from apps.beds.models import Bed, BedStatusLog, normalize_bed_code
from apps.core.events import emit_event


TRANSITION_ROLES = {
    (BedStatus.DISPONIBLE, BedStatus.RESERVADA): frozenset(
        (UserRole.ADMINISTRADOR, UserRole.MEDICO)
    ),
    (BedStatus.DISPONIBLE, BedStatus.OCUPADA): frozenset(
        (UserRole.ADMINISTRADOR, UserRole.MEDICO)
    ),
    (BedStatus.RESERVADA, BedStatus.OCUPADA): frozenset(
        (UserRole.ADMINISTRADOR, UserRole.MEDICO)
    ),
    (BedStatus.RESERVADA, BedStatus.DISPONIBLE): frozenset(
        (UserRole.ADMINISTRADOR, UserRole.MEDICO)
    ),
    (BedStatus.OCUPADA, BedStatus.EN_LIMPIEZA): frozenset(
        (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)
    ),
    (BedStatus.EN_LIMPIEZA, BedStatus.DISPONIBLE): frozenset(
        (UserRole.LIMPIEZA,)
    ),
    (BedStatus.EN_LIMPIEZA, BedStatus.EN_MANTENIMIENTO): frozenset(
        (UserRole.LIMPIEZA,)
    ),
    (BedStatus.DISPONIBLE, BedStatus.EN_MANTENIMIENTO): frozenset(
        (UserRole.ADMINISTRADOR, UserRole.ENFERMERIA, UserRole.MANTENIMIENTO)
    ),
    (BedStatus.EN_MANTENIMIENTO, BedStatus.DISPONIBLE): frozenset(
        (UserRole.MANTENIMIENTO,)
    ),
}

DEACTIVATABLE_STATUSES = frozenset(
    (BedStatus.DISPONIBLE, BedStatus.EN_MANTENIMIENTO)
)
_active_patient_guard = None
_bed_status_handler = None
BED_CODE_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9-]{0,19}\Z")


def _validated_bed_code(value):
    if not isinstance(value, str):
        raise ValidationError({"code": "El código debe ser texto."})
    normalized = normalize_bed_code(value)
    if not BED_CODE_PATTERN.fullmatch(normalized):
        raise ValidationError(
            {"code": "Use hasta 20 caracteres: letras, números y guiones."}
        )
    return normalized


def register_active_patient_guard(guard):
    global _active_patient_guard
    if not callable(guard):
        raise TypeError("La guardia de paciente activo debe ser invocable.")
    if _active_patient_guard is not None and _active_patient_guard is not guard:
        raise RuntimeError("Ya existe una guardia de paciente activo registrada.")
    _active_patient_guard = guard


def register_bed_status_handler(handler):
    global _bed_status_handler
    if not callable(handler):
        raise TypeError("El manejador de transiciones debe ser invocable.")
    if _bed_status_handler is not None and _bed_status_handler is not handler:
        raise RuntimeError("Ya existe un manejador de transiciones registrado.")
    _bed_status_handler = handler


def is_active_patient_guard_registered():
    return _active_patient_guard is not None


def is_bed_status_handler_registered():
    return _bed_status_handler is not None


def validate_bed_transition(*, from_status, to_status, role):
    if to_status not in BedStatus.values:
        raise ValidationError({"to_status": "El estado indicado no es válido."})

    allowed_roles = TRANSITION_ROLES.get((from_status, to_status))
    if allowed_roles is None:
        raise ValidationError(
            {"to_status": "La transición entre esos estados no está permitida."}
        )
    if role not in allowed_roles:
        raise PermissionDenied("Su rol no puede realizar esta transición.")


def allowed_transitions_for(
    *, status, role, is_active=True, has_active_patient=False
):
    if not is_active:
        return []
    return [
        to_status
        for (from_status, to_status), roles in TRANSITION_ROLES.items()
        if from_status == status and role in roles
        and not (
            to_status == BedStatus.EN_LIMPIEZA and has_active_patient
        )
    ]


@transaction.atomic
def create_bed(*, actor, data):
    normalized_data = dict(data)
    forbidden_fields = {"status", "is_active"}.intersection(normalized_data)
    if forbidden_fields:
        raise ValidationError(
            {
                field: "Este campo no puede definirse al registrar una cama."
                for field in sorted(forbidden_fields)
            }
        )
    if "code" in normalized_data:
        normalized_data["code"] = _validated_bed_code(normalized_data["code"])
    if "ward" in normalized_data:
        normalized_data["ward"] = normalized_data["ward"].strip()
    bed = Bed.objects.create(
        **normalized_data,
        status=BedStatus.DISPONIBLE,
        is_active=True,
    )
    BedStatusLog.objects.create(
        bed=bed,
        previous_status=None,
        new_status=bed.status,
        changed_by=actor,
    )
    return bed


@transaction.atomic
def update_bed(*, bed_id, data):
    normalized_data = dict(data)
    forbidden_fields = {"status", "is_active"}.intersection(normalized_data)
    if forbidden_fields:
        raise ValidationError(
            {
                field: "Este campo solo puede modificarse mediante su acción específica."
                for field in sorted(forbidden_fields)
            }
        )

    bed = get_object_or_404(Bed.objects.select_for_update(), pk=bed_id)
    if "code" in normalized_data:
        if not isinstance(normalized_data["code"], str):
            raise ValidationError({"code": "El código debe ser texto."})
        new_code = normalize_bed_code(normalized_data["code"])
        if new_code != bed.code:
            new_code = _validated_bed_code(new_code)
        normalized_data["code"] = new_code
    if "ward" in normalized_data:
        normalized_data["ward"] = normalized_data["ward"].strip()
        if not normalized_data["ward"]:
            raise ValidationError({"ward": "La sala es obligatoria."})

    if normalized_data:
        for field, value in normalized_data.items():
            setattr(bed, field, value)
        bed.save(update_fields=(*normalized_data, "updated_at"))
    return bed


def _change_bed_status(
    *,
    bed_id,
    actor,
    to_status,
    comment,
    bypass_active_patient_guard,
    task_reason=None,
):
    if not isinstance(comment, str):
        raise ValidationError({"comment": "El comentario debe ser texto."})
    if to_status == BedStatus.EN_MANTENIMIENTO:
        comment = comment.strip()
        if len(comment) > 200:
            raise ValidationError(
                {"comment": "El comentario no puede superar 200 caracteres."}
            )

    bed = get_object_or_404(Bed.objects.select_for_update(), pk=bed_id)
    if not bed.is_active:
        raise ValidationError({"detail": "No se puede cambiar el estado de una cama inactiva."})

    validate_bed_transition(
        from_status=bed.status,
        to_status=to_status,
        role=getattr(actor, "role", None),
    )
    if (
        not bypass_active_patient_guard
        and to_status == BedStatus.EN_LIMPIEZA
        and _active_patient_guard is not None
        and _active_patient_guard(bed.pk)
    ):
        raise ValidationError(
            {"to_status": "Use el egreso formal del paciente para liberar la cama."}
        )

    previous_status = bed.status
    bed.status = to_status
    bed.save(update_fields=("status", "updated_at"))
    BedStatusLog.objects.create(
        bed=bed,
        previous_status=previous_status,
        new_status=to_status,
        changed_by=actor,
        comment=comment,
    )
    if _bed_status_handler is not None:
        _bed_status_handler(
            bed=bed,
            previous_status=previous_status,
            actor=actor,
            comment=comment,
            task_reason=task_reason,
        )
    emit_event(
        "bed.status_changed",
        {
            "bed_id": bed.pk,
            "bed_code": bed.code,
            "previous_status": previous_status,
            "status": bed.status,
        },
    )
    return bed


@transaction.atomic
def change_bed_status(*, bed_id, actor, to_status, comment=""):
    return _change_bed_status(
        bed_id=bed_id,
        actor=actor,
        to_status=to_status,
        comment=comment,
        bypass_active_patient_guard=False,
    )


@transaction.atomic
def transition_bed_status_for_discharge(*, bed_id, actor, comment):
    return _change_bed_status(
        bed_id=bed_id,
        actor=actor,
        to_status=BedStatus.EN_LIMPIEZA,
        comment=comment,
        bypass_active_patient_guard=True,
        task_reason="egreso",
    )


def _validate_bed_administrator(actor):
    if getattr(actor, "role", None) != UserRole.ADMINISTRADOR:
        raise PermissionDenied("Se requiere el rol administrador.")


@transaction.atomic
def deactivate_bed(*, bed_id, actor):
    _validate_bed_administrator(actor)
    bed = get_object_or_404(Bed.objects.select_for_update(), pk=bed_id)
    if not bed.is_active:
        return bed
    if bed.status not in DEACTIVATABLE_STATUSES:
        raise ValidationError(
            {"detail": "Solo se pueden desactivar camas disponibles o en mantenimiento."}
        )
    bed.is_active = False
    bed.save(update_fields=("is_active", "updated_at"))
    return bed


@transaction.atomic
def activate_bed(*, bed_id, actor):
    _validate_bed_administrator(actor)
    bed = get_object_or_404(Bed.objects.select_for_update(), pk=bed_id)
    if not bed.is_active:
        bed.is_active = True
        bed.save(update_fields=("is_active", "updated_at"))
    return bed
