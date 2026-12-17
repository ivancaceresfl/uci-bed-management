from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.clinical.choices import ClinicalEventType, MedicationOrderStatus, MedicationRoute
from apps.core.events import emit_event
from apps.clinical.models import (
    MedicationOrder,
    MedicationOrderLog,
    drug_key,
    normalize_drug,
    normalize_route,
)
from apps.waitlist.services import (
    active_inpatient_entries,
    lock_active_inpatient_entry,
)


CLINICAL_READ_ROLES = frozenset(
    (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)
)
CLINICAL_WRITE_ROLES = frozenset((UserRole.ADMINISTRADOR, UserRole.MEDICO))


def _validate_role(actor, allowed_roles, message):
    if getattr(actor, "role", None) not in allowed_roles:
        raise PermissionDenied(message)


def _validate_order_values(*, drug, dose, route, frequency_hours):
    if not isinstance(drug, str) or not normalize_drug(drug):
        raise ValidationError({"drug": "El fármaco es obligatorio."})
    if len(normalize_drug(drug)) > 120:
        raise ValidationError({"drug": "El fármaco no puede superar 120 caracteres."})
    if not isinstance(dose, str) or not dose.strip():
        raise ValidationError({"dose": "La dosis es obligatoria."})
    if len(dose.strip()) > 100:
        raise ValidationError({"dose": "La dosis no puede superar 100 caracteres."})
    if not isinstance(route, str):
        raise ValidationError({"route": "La vía indicada no es válida."})
    route = normalize_route(route)
    if route not in MedicationRoute.values:
        raise ValidationError({"route": "La vía indicada no es válida."})
    if isinstance(frequency_hours, bool) or not isinstance(frequency_hours, int):
        raise ValidationError(
            {"frequency_hours": "La frecuencia debe ser un entero de 1 a 24."}
        )
    if not 1 <= frequency_hours <= 24:
        raise ValidationError(
            {"frequency_hours": "La frecuencia debe estar entre 1 y 24 horas."}
        )


def _write_order_event(*, order, actor, event_type):
    MedicationOrderLog.objects.create(
        order=order,
        changed_by=actor,
        event_type=event_type,
    )


@transaction.atomic
def create_medication_order(
    *,
    actor,
    entry_id,
    drug,
    dose,
    route,
    frequency_hours,
    start_at,
):
    _validate_role(
        actor,
        CLINICAL_WRITE_ROLES,
        "Su rol no puede crear indicaciones médicas.",
    )
    _validate_order_values(
        drug=drug,
        dose=dose,
        route=route,
        frequency_hours=frequency_hours,
    )
    normalized_drug = normalize_drug(drug)
    normalized_key = drug_key(normalized_drug)
    route = normalize_route(route)
    entry = lock_active_inpatient_entry(entry_id=entry_id)
    if MedicationOrder.objects.filter(
        entry=entry,
        drug_key=normalized_key,
        route=route,
        status=MedicationOrderStatus.ACTIVA,
    ).exists():
        raise ValidationError(
            {"drug": "Ya existe una indicación activa con ese fármaco y vía."}
        )

    try:
        with transaction.atomic():
            order = MedicationOrder.objects.create(
                entry=entry,
                drug=normalized_drug,
                drug_key=normalized_key,
                dose=dose.strip(),
                route=route,
                frequency_hours=frequency_hours,
                start_at=start_at,
                status=MedicationOrderStatus.ACTIVA,
                created_by=actor,
            )
    except IntegrityError as error:
        raise ValidationError(
            {"drug": "Ya existe una indicación activa con ese fármaco y vía."}
        ) from error

    _write_order_event(
        order=order,
        actor=actor,
        event_type=ClinicalEventType.CREADA,
    )
    bed = entry.assigned_bed
    emit_event(
        "clinical.indication_created",
        {
            "bed_id": entry.assigned_bed_id,
            "bed_code": bed.code,
        },
    )
    return order


@transaction.atomic
def suspend_medication_order(*, order_id, actor, reason):
    _validate_role(
        actor,
        CLINICAL_WRITE_ROLES,
        "Su rol no puede suspender indicaciones médicas.",
    )
    if not isinstance(reason, str):
        raise ValidationError({"reason": "El motivo de suspensión es obligatorio."})
    reason = reason.strip()
    if not reason:
        raise ValidationError({"reason": "El motivo de suspensión es obligatorio."})
    if len(reason) > 200:
        raise ValidationError(
            {"reason": "El motivo de suspensión no puede superar 200 caracteres."}
        )

    order = get_object_or_404(
        MedicationOrder.objects.select_for_update(),
        pk=order_id,
    )
    if order.status != MedicationOrderStatus.ACTIVA:
        raise ValidationError(
            {"status": "Solo se puede suspender una indicación activa."}
        )

    order.status = MedicationOrderStatus.SUSPENDIDA
    order.suspend_reason = reason
    order.save(update_fields=("status", "suspend_reason", "updated_at"))
    _write_order_event(
        order=order,
        actor=actor,
        event_type=ClinicalEventType.SUSPENDIDA,
    )
    return order


def get_medication_orders(*, entry_id):
    return MedicationOrder.objects.filter(entry_id=entry_id).select_related(
        "created_by",
    )


def get_active_patient_by_bed(*, bed_id):
    return get_object_or_404(
        active_inpatient_entries().select_related("assigned_bed"),
        assigned_bed_id=bed_id,
    )
