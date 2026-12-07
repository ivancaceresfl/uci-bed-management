from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.choices import UserRole
from apps.beds.choices import BedStatus
from apps.beds.models import Bed
from apps.beds.services import change_bed_status
from apps.core.events import emit_event
from apps.housekeeping.choices import (
    BedTaskStatus,
    BedTaskType,
    CleaningTaskReason,
)
from apps.housekeeping.models import BedTask, OPEN_TASK_STATUSES


TASK_ROLE_BY_TYPE = {
    BedTaskType.LIMPIEZA: UserRole.LIMPIEZA,
    BedTaskType.MANTENIMIENTO: UserRole.MANTENIMIENTO,
}
TASK_TYPE_BY_BED_STATUS = {
    BedStatus.EN_LIMPIEZA: BedTaskType.LIMPIEZA,
    BedStatus.EN_MANTENIMIENTO: BedTaskType.MANTENIMIENTO,
}


def _validate_role(actor, task_type):
    if getattr(actor, "role", None) != TASK_ROLE_BY_TYPE[task_type]:
        raise PermissionDenied(
            "Solo el rol correspondiente puede iniciar o finalizar esta tarea."
        )


def _emit_task_event(task):
    emit_event(
        "housekeeping.task_changed",
        {
            "task_id": task.pk,
            "bed_id": task.bed_id,
            "bed_code": task.bed.code,
            "task_type": task.task_type,
            "status": task.status,
        },
    )


def _open_task_queryset(*, bed_id, task_type):
    return BedTask.objects.select_for_update().filter(
        bed_id=bed_id,
        task_type=task_type,
        status__in=OPEN_TASK_STATUSES,
    ).order_by("pk")


def handle_bed_status_transition(
    *,
    bed,
    previous_status,
    actor,
    comment,
    task_reason=None,
):
    now = timezone.now()
    previous_task_type = TASK_TYPE_BY_BED_STATUS.get(previous_status)
    if previous_task_type is not None and bed.status != previous_status:
        task = _open_task_queryset(
            bed_id=bed.pk,
            task_type=previous_task_type,
        ).first()
        if task is not None:
            if task.status == BedTaskStatus.PENDIENTE:
                task.started_by = actor
                task.started_at = now
            task.status = BedTaskStatus.FINALIZADA
            task.finished_by = actor
            task.finished_at = now
            task.save(
                update_fields=(
                    "status",
                    "started_by",
                    "started_at",
                    "finished_by",
                    "finished_at",
                    "updated_at",
                )
            )
            task.bed = bed
            _emit_task_event(task)

    new_task_type = TASK_TYPE_BY_BED_STATUS.get(bed.status)
    if new_task_type is None or bed.status == previous_status:
        return

    if new_task_type == BedTaskType.LIMPIEZA:
        reason = (
            CleaningTaskReason.EGRESO
            if task_reason == CleaningTaskReason.EGRESO
            else CleaningTaskReason.OTRO
        )
    else:
        reason = comment.strip()
    try:
        with transaction.atomic():
            task = BedTask.objects.create(
                bed=bed,
                task_type=new_task_type,
                status=BedTaskStatus.PENDIENTE,
                reason=reason,
                requested_by=actor,
                is_system_generated=False,
            )
    except IntegrityError as error:
        raise ValidationError(
            {"status": "Ya existe una tarea abierta para esta cama y tipo."}
        ) from error
    task.bed = bed
    _emit_task_event(task)


def _lock_bed_then_task(*, task_id):
    bed_id = (
        BedTask.objects.filter(pk=task_id)
        .values_list("bed_id", flat=True)
        .first()
    )
    if bed_id is None:
        get_object_or_404(BedTask, pk=task_id)
    bed = get_object_or_404(Bed.objects.select_for_update(), pk=bed_id)
    task = get_object_or_404(BedTask.objects.select_for_update(), pk=task_id)
    if task.bed_id != bed.pk:
        raise ValidationError({"bed": "La cama de la tarea cambió durante la operación."})
    return bed, task


@transaction.atomic
def start_bed_task(*, task_id, actor):
    bed, task = _lock_bed_then_task(task_id=task_id)
    _validate_role(actor, task.task_type)
    if task.status != BedTaskStatus.PENDIENTE:
        raise ValidationError({"status": "Solo se puede iniciar una tarea pendiente."})
    if bed.status != (
        BedStatus.EN_LIMPIEZA
        if task.task_type == BedTaskType.LIMPIEZA
        else BedStatus.EN_MANTENIMIENTO
    ):
        raise ValidationError({"status": "La cama ya no está en el estado de esta tarea."})

    task.status = BedTaskStatus.EN_PROCESO
    task.started_by = actor
    task.started_at = timezone.now()
    task.save(
        update_fields=("status", "started_by", "started_at", "updated_at")
    )
    _emit_task_event(task)
    return task


@transaction.atomic
def finish_bed_task(*, task_id, actor, requires_maintenance=False):
    if not isinstance(requires_maintenance, bool):
        raise ValidationError(
            {"requires_maintenance": "El valor debe ser booleano."}
        )
    bed, task = _lock_bed_then_task(task_id=task_id)
    _validate_role(actor, task.task_type)
    if (
        task.task_type == BedTaskType.MANTENIMIENTO
        and requires_maintenance
    ):
        raise ValidationError(
            {"requires_maintenance": "Solo aplica a tareas de limpieza."}
        )

    if task.status != BedTaskStatus.EN_PROCESO:
        raise ValidationError(
            {"status": "Solo se puede finalizar una tarea en proceso."}
        )
    expected_bed_status = (
        BedStatus.EN_LIMPIEZA
        if task.task_type == BedTaskType.LIMPIEZA
        else BedStatus.EN_MANTENIMIENTO
    )
    if bed.status != expected_bed_status:
        raise ValidationError({"status": "La cama ya no está en el estado de esta tarea."})

    target_status = (
        BedStatus.EN_MANTENIMIENTO
        if task.task_type == BedTaskType.LIMPIEZA and requires_maintenance
        else BedStatus.DISPONIBLE
    )
    change_bed_status(
        bed_id=bed.pk,
        actor=actor,
        to_status=target_status,
        comment="",
    )
    task.refresh_from_db()
    return task


def bed_task_queryset_for_role(*, role, status=None):
    if role not in (
        UserRole.ADMINISTRADOR,
        UserRole.LIMPIEZA,
        UserRole.MANTENIMIENTO,
    ):
        raise PermissionDenied("Su rol no puede consultar la bandeja de tareas.")

    queryset = BedTask.objects.select_related(
        "bed",
        "requested_by",
        "started_by",
        "finished_by",
    )
    if role == UserRole.LIMPIEZA:
        queryset = queryset.filter(task_type=BedTaskType.LIMPIEZA)
    elif role == UserRole.MANTENIMIENTO:
        queryset = queryset.filter(task_type=BedTaskType.MANTENIMIENTO)

    if status is None:
        queryset = queryset.filter(status__in=OPEN_TASK_STATUSES)
    elif status not in BedTaskStatus.values:
        raise ValidationError({"status": "El estado de tarea no es válido."})
    elif status == BedTaskStatus.FINALIZADA and role != UserRole.ADMINISTRADOR:
        raise PermissionDenied("Solo el administrador puede consultar tareas finalizadas.")
    else:
        queryset = queryset.filter(status=status)
    return queryset.order_by("created_at", "pk")


def sync_bed_tasks():
    created_count = 0
    with transaction.atomic():
        beds = Bed.objects.select_for_update().filter(
            status__in=tuple(TASK_TYPE_BY_BED_STATUS),
        ).order_by("pk")
        for bed in beds:
            task_type = TASK_TYPE_BY_BED_STATUS[bed.status]
            if _open_task_queryset(
                bed_id=bed.pk,
                task_type=task_type,
            ).exists():
                continue
            reason = (
                CleaningTaskReason.OTRO
                if task_type == BedTaskType.LIMPIEZA
                else ""
            )
            task = BedTask.objects.create(
                bed=bed,
                task_type=task_type,
                status=BedTaskStatus.PENDIENTE,
                reason=reason,
                requested_by=None,
                is_system_generated=True,
            )
            task.bed = bed
            _emit_task_event(task)
            created_count += 1
    return created_count
