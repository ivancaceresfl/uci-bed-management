from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from django.db.models import F, Q

from apps.beds.models import Bed
from apps.core.models import BaseModel
from apps.housekeeping.choices import (
    BedTaskStatus,
    BedTaskType,
    CleaningTaskReason,
)


OPEN_TASK_STATUSES = (BedTaskStatus.PENDIENTE, BedTaskStatus.EN_PROCESO)


class BedTask(BaseModel):
    bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        related_name="housekeeping_tasks",
    )
    task_type = models.CharField(max_length=20, choices=BedTaskType.choices)
    status = models.CharField(
        max_length=20,
        choices=BedTaskStatus.choices,
        default=BedTaskStatus.PENDIENTE,
    )
    reason = models.CharField(max_length=200, blank=True, default="")
    is_system_generated = models.BooleanField(default=False)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bed_tasks_requested",
        null=True,
        blank=True,
    )
    started_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bed_tasks_started",
        null=True,
        blank=True,
    )
    started_at = models.DateTimeField(null=True, blank=True)
    finished_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bed_tasks_finished",
        null=True,
        blank=True,
    )
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("created_at", "pk")
        indexes = (
            models.Index(
                fields=("task_type", "status", "created_at"),
                name="house_task_type_status_ix",
            ),
            models.Index(
                fields=("bed", "task_type", "status"),
                name="house_task_bed_status_ix",
            ),
        )
        constraints = (
            models.UniqueConstraint(
                fields=("bed", "task_type"),
                condition=Q(status__in=OPEN_TASK_STATUSES),
                name="house_open_bed_task_uq",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status=BedTaskStatus.PENDIENTE,
                        started_by__isnull=True,
                        started_at__isnull=True,
                        finished_by__isnull=True,
                        finished_at__isnull=True,
                    )
                    | Q(
                        status=BedTaskStatus.EN_PROCESO,
                        started_by__isnull=False,
                        started_at__isnull=False,
                        finished_by__isnull=True,
                        finished_at__isnull=True,
                    )
                    | Q(
                        status=BedTaskStatus.FINALIZADA,
                        started_by__isnull=False,
                        started_at__isnull=False,
                        finished_by__isnull=False,
                        finished_at__isnull=False,
                    )
                ),
                name="house_task_status_times_ck",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        task_type=BedTaskType.LIMPIEZA,
                        reason__in=CleaningTaskReason.values,
                    )
                    | Q(task_type=BedTaskType.MANTENIMIENTO)
                ),
                name="house_task_reason_type_ck",
            ),
            models.CheckConstraint(
                condition=(
                    Q(is_system_generated=True, requested_by__isnull=True)
                    | Q(is_system_generated=False, requested_by__isnull=False)
                ),
                name="house_task_requester_source_ck",
            ),
            models.CheckConstraint(
                condition=(
                    Q(started_at__isnull=True)
                    | Q(finished_at__isnull=True)
                    | Q(finished_at__gte=F("started_at"))
                ),
                name="house_task_time_order_ck",
            ),
        )

    def clean(self):
        errors = {}
        if self.task_type not in BedTaskType.values:
            errors["task_type"] = "El tipo de tarea no es válido."
        if self.status not in BedTaskStatus.values:
            errors["status"] = "El estado de tarea no es válido."
        if not isinstance(self.reason, str):
            errors["reason"] = "El motivo debe ser texto."
        else:
            self.reason = self.reason.strip()
            if len(self.reason) > 200:
                errors["reason"] = "El motivo no puede superar 200 caracteres."
            elif (
                self.task_type == BedTaskType.LIMPIEZA
                and self.reason not in CleaningTaskReason.values
            ):
                errors["reason"] = "La categoría de limpieza no es válida."
        if self.status == BedTaskStatus.PENDIENTE and any(
            value is not None
            for value in (
                self.started_by_id,
                self.started_at,
                self.finished_by_id,
                self.finished_at,
            )
        ):
            errors["status"] = "Una tarea pendiente no tiene marcas de inicio o fin."
        elif self.status == BedTaskStatus.EN_PROCESO and (
            self.started_by_id is None
            or self.started_at is None
            or self.finished_by_id is not None
            or self.finished_at is not None
        ):
            errors["status"] = "La tarea en proceso requiere inicio y no debe tener fin."
        elif self.status == BedTaskStatus.FINALIZADA and any(
            value is None
            for value in (
                self.started_by_id,
                self.started_at,
                self.finished_by_id,
                self.finished_at,
            )
        ):
            errors["status"] = "La tarea finalizada requiere inicio y fin."
        if errors:
            raise DjangoValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Tarea de cama #{self.pk}"
