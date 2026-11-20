from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.beds.choices import BedStatus
from apps.beds.models import Bed, BedStatusLog, normalize_bed_code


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
        (UserRole.ADMINISTRADOR, UserRole.LIMPIEZA)
    ),
    (BedStatus.EN_LIMPIEZA, BedStatus.EN_MANTENIMIENTO): frozenset(
        (UserRole.ADMINISTRADOR, UserRole.LIMPIEZA)
    ),
    (BedStatus.DISPONIBLE, BedStatus.EN_MANTENIMIENTO): frozenset(
        (UserRole.ADMINISTRADOR, UserRole.ENFERMERIA, UserRole.MANTENIMIENTO)
    ),
    (BedStatus.EN_MANTENIMIENTO, BedStatus.DISPONIBLE): frozenset(
        (UserRole.ADMINISTRADOR, UserRole.MANTENIMIENTO)
    ),
}

DEACTIVATABLE_STATUSES = frozenset(
    (BedStatus.DISPONIBLE, BedStatus.EN_MANTENIMIENTO)
)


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


def allowed_transitions_for(*, status, role, is_active=True):
    if not is_active:
        return []
    return [
        to_status
        for (from_status, to_status), roles in TRANSITION_ROLES.items()
        if from_status == status and role in roles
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
        normalized_data["code"] = normalize_bed_code(normalized_data["code"])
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
def change_bed_status(*, bed_id, actor, to_status, comment=""):
    bed = get_object_or_404(Bed.objects.select_for_update(), pk=bed_id)
    if not bed.is_active:
        raise ValidationError({"detail": "No se puede cambiar el estado de una cama inactiva."})

    validate_bed_transition(
        from_status=bed.status,
        to_status=to_status,
        role=getattr(actor, "role", None),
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
    return bed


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
