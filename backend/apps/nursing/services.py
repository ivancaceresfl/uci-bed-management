from datetime import date, datetime, time, timedelta, timezone as datetime_timezone
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.clinical.choices import ClinicalEventType, MedicationOrderStatus
from apps.clinical.models import MedicationOrder, MedicationOrderLog
from apps.nursing.choices import DoseStatus, MedicationAdministrationStatus, MedicationShift
from apps.nursing.models import MedicationAdministration, VitalSigns
from apps.waitlist.services import (
    active_inpatient_entries,
    lock_active_inpatient_entry,
)


LOCAL_TIME_ZONE = ZoneInfo("America/La_Paz")
UTC = datetime_timezone.utc
NURSING_READ_ROLES = frozenset(
    (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)
)
NURSING_WRITE_ROLES = frozenset((UserRole.ENFERMERIA,))
ADMINISTRATION_EARLY_WINDOW = timedelta(minutes=60)
ADMINISTRATION_LATE_WINDOW = timedelta(hours=24)
ON_TIME_WINDOW = timedelta(minutes=30)


def _validate_role(actor, allowed_roles, message):
    if getattr(actor, "role", None) not in allowed_roles:
        raise PermissionDenied(message)


def utc_seconds(value):
    if not isinstance(value, datetime) or timezone.is_naive(value):
        raise ValueError("La fecha debe incluir zona horaria.")
    return value.astimezone(UTC).replace(microsecond=0)


def scheduled_doses(order, start_window, end_window):
    start = utc_seconds(start_window)
    end = utc_seconds(end_window)
    order_start = utc_seconds(order.start_at)
    if end < start:
        return []

    interval_seconds = order.frequency_hours * 3600
    start_delta = start - order_start
    end_delta = end - order_start
    start_offset = start_delta.days * 86400 + start_delta.seconds
    end_offset = end_delta.days * 86400 + end_delta.seconds
    first_k = max(
        0,
        -(-start_offset // interval_seconds),
    )
    last_k = end_offset // interval_seconds
    if last_k < first_k:
        return []
    return [
        order_start + timedelta(seconds=k * interval_seconds)
        for k in range(first_k, last_k + 1)
    ]


def current_shift_window(now=None):
    instant = now if now is not None else timezone.now()
    if not isinstance(instant, datetime) or timezone.is_naive(instant):
        raise ValueError("La fecha del turno debe incluir zona horaria.")
    instant = instant.astimezone(LOCAL_TIME_ZONE)
    local_date = instant.date()
    local_time = instant.timetz().replace(tzinfo=None)

    if time(6) <= local_time < time(14):
        shift = MedicationShift.MANANA
        start_date = local_date
        start_time, end_time = time(6), time(14)
        end_date = local_date
    elif time(14) <= local_time < time(22):
        shift = MedicationShift.TARDE
        start_date = local_date
        start_time, end_time = time(14), time(22)
        end_date = local_date
    else:
        shift = MedicationShift.NOCHE
        if local_time < time(6):
            start_date = local_date - timedelta(days=1)
            end_date = local_date
        else:
            start_date = local_date
            end_date = local_date + timedelta(days=1)
        start_time, end_time = time(22), time(6)

    local_start = datetime.combine(
        start_date,
        start_time,
        tzinfo=LOCAL_TIME_ZONE,
    )
    local_end = datetime.combine(
        end_date,
        end_time,
        tzinfo=LOCAL_TIME_ZONE,
    )
    return (
        shift,
        local_start.astimezone(UTC).replace(microsecond=0),
        local_end.astimezone(UTC).replace(microsecond=0),
    )


def classify_dose(*, scheduled_for, now, administration=None):
    scheduled = utc_seconds(scheduled_for)
    instant = utc_seconds(now)
    if administration is not None:
        if administration.status == MedicationAdministrationStatus.OMITIDA:
            return DoseStatus.OMITIDA
        if utc_seconds(administration.recorded_at) <= scheduled + ON_TIME_WINDOW:
            return DoseStatus.ADMINISTRADA_A_TIEMPO
        return DoseStatus.ADMINISTRADA_CON_RETRASO

    elapsed = instant - scheduled
    if elapsed <= ON_TIME_WINDOW:
        return DoseStatus.PENDIENTE
    if elapsed <= ADMINISTRATION_LATE_WINDOW:
        return DoseStatus.ATRASADA
    return DoseStatus.VENCIDA


@transaction.atomic
def record_vital_signs(*, actor, entry_id, data):
    _validate_role(
        actor,
        NURSING_WRITE_ROLES,
        "Solo enfermería puede registrar signos vitales.",
    )
    entry = lock_active_inpatient_entry(entry_id=entry_id)
    return VitalSigns.objects.create(
        entry=entry,
        recorded_by=actor,
        recorded_at=timezone.now().replace(microsecond=0),
        **data,
    )


@transaction.atomic
def record_medication_administration(
    *,
    actor,
    medication_order_id,
    scheduled_for,
    status,
    omit_reason="",
    now=None,
):
    _validate_role(
        actor,
        NURSING_WRITE_ROLES,
        "Solo enfermería puede registrar administraciones.",
    )
    if status not in MedicationAdministrationStatus.values:
        raise ValidationError({"status": "El estado de administración no es válido."})
    if not isinstance(omit_reason, str):
        raise ValidationError({"omit_reason": "El motivo debe ser texto."})
    omit_reason = omit_reason.strip()
    if len(omit_reason) > 200:
        raise ValidationError(
            {"omit_reason": "El motivo no puede superar 200 caracteres."}
        )
    if status == MedicationAdministrationStatus.OMITIDA and not omit_reason:
        raise ValidationError({"omit_reason": "El motivo de omisión es obligatorio."})
    if status == MedicationAdministrationStatus.ADMINISTRADA and omit_reason:
        raise ValidationError(
            {"omit_reason": "Una dosis administrada no debe incluir motivo de omisión."}
        )

    order = get_object_or_404(
        MedicationOrder.objects.select_for_update(),
        pk=medication_order_id,
    )
    if order.status != MedicationOrderStatus.ACTIVA:
        raise ValidationError(
            {"medication_order": "Solo se pueden registrar dosis de indicaciones activas."}
        )
    lock_active_inpatient_entry(entry_id=order.entry_id)

    scheduled = utc_seconds(scheduled_for)
    if scheduled not in scheduled_doses(order, scheduled, scheduled):
        raise ValidationError(
            {"scheduled_for": "La hora no corresponde a una dosis programada."}
        )

    instant = utc_seconds(now or timezone.now())
    if (
        instant < scheduled - ADMINISTRATION_EARLY_WINDOW
        or instant > scheduled + ADMINISTRATION_LATE_WINDOW
    ):
        raise ValidationError(
            {"scheduled_for": "La dosis solo puede registrarse entre 60 minutos antes y 24 horas después."}
        )

    try:
        with transaction.atomic():
            return MedicationAdministration.objects.create(
                medication_order=order,
                scheduled_for=scheduled,
                recorded_at=timezone.now().replace(microsecond=0),
                status=status,
                omit_reason=omit_reason,
                recorded_by=actor,
            )
    except IntegrityError as error:
        raise ValidationError(
            {"scheduled_for": "Esta dosis ya fue registrada."}
        ) from error


def _serialize_dose(*, order, scheduled_for, administration, now):
    entry = order.entry
    return {
        "medication_order_id": order.pk,
        "full_name": entry.full_name,
        "bed_id": entry.assigned_bed_id,
        "bed_code": entry.assigned_bed.code,
        "drug": order.drug,
        "dose": order.dose,
        "route": order.route,
        "scheduled_for": scheduled_for.isoformat(),
        "status": classify_dose(
            scheduled_for=scheduled_for,
            now=now,
            administration=administration,
        ),
    }


def _suspension_time(order):
    events = getattr(order, "suspension_events", ())
    if not events:
        return None
    return utc_seconds(events[0].created_at)


def get_medication_checklist(*, now=None):
    instant = utc_seconds(now or timezone.now())
    shift, shift_start, shift_end = current_shift_window(instant)
    shift_last_second = shift_end - timedelta(seconds=1)
    overdue_start = instant - ADMINISTRATION_LATE_WINDOW
    overdue_end = min(
        shift_start - timedelta(seconds=1),
        instant - ON_TIME_WINDOW - timedelta(seconds=1),
    )

    entries = list(
        active_inpatient_entries()
        .select_related("assigned_bed")
        .order_by("pk")
    )
    entry_by_id = {entry.pk: entry for entry in entries}
    entry_ids = tuple(entry_by_id)
    if not entry_ids:
        return {
            "shift": shift,
            "shift_start": shift_start.isoformat(),
            "shift_end": shift_end.isoformat(),
            "current_doses": [],
            "overdue_doses": [],
        }

    suspension_events = MedicationOrderLog.objects.filter(
        event_type=ClinicalEventType.SUSPENDIDA,
    ).order_by("created_at", "pk")
    orders = list(
        MedicationOrder.objects.filter(
            entry_id__in=entry_ids,
            status__in=(
                MedicationOrderStatus.ACTIVA,
                MedicationOrderStatus.SUSPENDIDA,
            ),
        )
        .select_related("entry", "entry__assigned_bed")
        .prefetch_related(
            Prefetch(
                "events",
                queryset=suspension_events,
                to_attr="suspension_events",
            )
        )
        .order_by("pk")
    )
    order_by_id = {order.pk: order for order in orders}
    order_ids = tuple(order_by_id)
    if not order_ids:
        return {
            "shift": shift,
            "shift_start": shift_start.isoformat(),
            "shift_end": shift_end.isoformat(),
            "current_doses": [],
            "overdue_doses": [],
        }

    window_start = min(shift_start, overdue_start)
    administrations = list(
        MedicationAdministration.objects.filter(
            medication_order_id__in=order_ids,
            scheduled_for__gte=window_start,
            scheduled_for__lt=shift_end,
        ).order_by("scheduled_for", "pk")
    )
    administration_by_dose = {
        (administration.medication_order_id, utc_seconds(administration.scheduled_for)):
            administration
        for administration in administrations
    }

    current_doses = []
    for order in orders:
        if order.status == MedicationOrderStatus.ACTIVA:
            for scheduled in scheduled_doses(order, shift_start, shift_last_second):
                current_doses.append(
                    _serialize_dose(
                        order=order,
                        scheduled_for=scheduled,
                        administration=administration_by_dose.get((order.pk, scheduled)),
                        now=instant,
                    )
                )
            continue

        suspended_at = _suspension_time(order)
        if suspended_at is None:
            continue
        for administration in administrations:
            scheduled = utc_seconds(administration.scheduled_for)
            if (
                administration.medication_order_id == order.pk
                and scheduled < suspended_at
                and shift_start <= scheduled <= shift_last_second
            ):
                current_doses.append(
                    _serialize_dose(
                        order=order,
                        scheduled_for=scheduled,
                        administration=administration,
                        now=instant,
                    )
                )

    overdue_doses = []
    if overdue_end >= overdue_start:
        for order in orders:
            if order.status != MedicationOrderStatus.ACTIVA:
                continue
            for scheduled in scheduled_doses(order, overdue_start, overdue_end):
                if shift_start <= scheduled < shift_end:
                    continue
                administration = administration_by_dose.get((order.pk, scheduled))
                if administration is not None:
                    continue
                if classify_dose(
                    scheduled_for=scheduled,
                    now=instant,
                ) != DoseStatus.ATRASADA:
                    continue
                overdue_doses.append(
                    _serialize_dose(
                        order=order,
                        scheduled_for=scheduled,
                        administration=None,
                        now=instant,
                    )
                )

    return {
        "shift": shift,
        "shift_start": shift_start.isoformat(),
        "shift_end": shift_end.isoformat(),
        "current_doses": current_doses,
        "overdue_doses": overdue_doses,
    }
