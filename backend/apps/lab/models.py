from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Length
from django.db.models.lookups import LessThanOrEqual

from apps.core.models import BaseModel
from apps.lab.choices import LabEventType, LabExam, LabPriority, LabRequestStatus
from apps.waitlist.models import WaitlistEntry


class LabRequest(BaseModel):
    entry = models.ForeignKey(
        WaitlistEntry,
        on_delete=models.PROTECT,
        related_name="lab_requests",
    )
    exam = models.CharField(max_length=30, choices=LabExam.choices)
    priority = models.CharField(
        max_length=10,
        choices=LabPriority.choices,
        default=LabPriority.RUTINA,
    )
    notes = models.CharField(max_length=200, blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=LabRequestStatus.choices,
        default=LabRequestStatus.PENDIENTE,
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="lab_requests_created",
    )
    sampled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="lab_samples_taken",
        null=True,
        blank=True,
    )
    sampled_at = models.DateTimeField(null=True, blank=True)
    result_text = models.TextField(blank=True, default="")
    resulted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="lab_results_entered",
        null=True,
        blank=True,
    )
    resulted_at = models.DateTimeField(null=True, blank=True)
    result_seen_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        ordering = ("created_at", "pk")
        indexes = (
            models.Index(
                fields=("entry", "status", "created_at"),
                name="lab_entry_status_created_idx",
            ),
            models.Index(
                fields=("status", "priority", "created_at"),
                name="lab_status_priority_created_ix",
            ),
        )
        constraints = (
            models.CheckConstraint(
                condition=Q(LessThanOrEqual(Length("result_text"), 2000)),
                name="lab_result_text_max_length_ck",
            ),
        )

    def clean(self):
        errors = {}
        if not isinstance(self.notes, str):
            errors["notes"] = "Las notas deben ser texto."
        else:
            self.notes = self.notes.strip()
        if not isinstance(self.result_text, str):
            errors["result_text"] = "El resultado debe ser texto."
        else:
            self.result_text = self.result_text.strip()
        if not isinstance(self.cancel_reason, str):
            errors["cancel_reason"] = "El motivo debe ser texto."
        else:
            self.cancel_reason = self.cancel_reason.strip()
        if not isinstance(self.exam, str) or self.exam not in LabExam.values:
            errors["exam"] = "El examen indicado no es válido."
        if not isinstance(self.priority, str) or self.priority not in LabPriority.values:
            errors["priority"] = "La prioridad indicada no es válida."
        if not isinstance(self.status, str) or self.status not in LabRequestStatus.values:
            errors["status"] = "El estado de la solicitud no es válido."
        if isinstance(self.notes, str) and len(self.notes) > 200:
            errors["notes"] = "Las notas no pueden superar 200 caracteres."
        if isinstance(self.result_text, str) and len(self.result_text) > 2000:
            errors["result_text"] = "El resultado no puede superar 2000 caracteres."
        if isinstance(self.cancel_reason, str) and len(self.cancel_reason) > 200:
            errors["cancel_reason"] = "El motivo no puede superar 200 caracteres."
        if (
            self.status == LabRequestStatus.COMPLETADA
            and not self.result_text
        ):
            errors["result_text"] = "El resultado es obligatorio."
        if (
            self.status == LabRequestStatus.CANCELADA
            and not self.cancel_reason
        ):
            errors["cancel_reason"] = "El motivo de cancelación es obligatorio."
        if errors:
            raise DjangoValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Solicitud de laboratorio #{self.pk}"


class LabRequestLog(BaseModel):
    request = models.ForeignKey(
        LabRequest,
        on_delete=models.PROTECT,
        related_name="events",
    )
    event_type = models.CharField(max_length=30, choices=LabEventType.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="lab_request_events",
    )

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = (
            models.Index(
                fields=("request", "created_at"),
                name="lab_event_request_created_idx",
            ),
        )

    def __str__(self):
        return f"Evento de laboratorio #{self.pk}"
