from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from django.db.models import Q

from apps.beds.models import Bed
from apps.core.models import BaseModel
from apps.waitlist.choices import (
    DischargeReason,
    Severity,
    WaitlistEventType,
    WaitlistStatus,
)


def normalize_document_number(value):
    return " ".join(value.split()).upper()


class WaitlistEntry(BaseModel):
    full_name = models.CharField(max_length=150)
    document_number = models.CharField(max_length=50)
    age = models.PositiveSmallIntegerField()
    reason = models.TextField()
    severity = models.CharField(max_length=20, choices=Severity.choices)
    status = models.CharField(
        max_length=20,
        choices=WaitlistStatus.choices,
        default=WaitlistStatus.EN_ESPERA,
    )
    assigned_bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        related_name="waitlist_entries",
        null=True,
        blank=True,
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="waitlist_assignments",
        null=True,
        blank=True,
    )
    assigned_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.TextField(blank=True, default="")
    discharge_reason = models.CharField(
        max_length=20,
        choices=DischargeReason.choices,
        blank=True,
        default="",
    )
    discharged_at = models.DateTimeField(null=True, blank=True)
    discharged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="waitlist_discharges",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ("created_at", "pk")
        indexes = (
            models.Index(
                fields=("status", "created_at"),
                name="waitentry_status_time_idx",
            ),
            models.Index(
                fields=("assigned_bed", "status", "assigned_at"),
                name="waitentry_bed_assign_idx",
            ),
        )
        constraints = (
            models.UniqueConstraint(
                fields=("document_number",),
                condition=Q(status=WaitlistStatus.EN_ESPERA),
                name="waitentry_pending_doc_uniq",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status=WaitlistStatus.EGRESADO,
                        discharge_reason__in=DischargeReason.values,
                        discharged_at__isnull=False,
                        discharged_by__isnull=False,
                        assigned_bed__isnull=False,
                        assigned_by__isnull=False,
                        assigned_at__isnull=False,
                    )
                    | (
                        ~Q(status=WaitlistStatus.EGRESADO)
                        & Q(
                            discharge_reason="",
                            discharged_at__isnull=True,
                            discharged_by__isnull=True,
                        )
                    )
                ),
                name="waitentry_discharge_state_ck",
            ),
        )

    def save(self, *args, **kwargs):
        if self.document_number:
            self.document_number = normalize_document_number(self.document_number)
        if self.full_name:
            self.full_name = self.full_name.strip()
        if not self.full_name:
            raise DjangoValidationError({"full_name": "El nombre es obligatorio."})
        if not self.document_number:
            raise DjangoValidationError(
                {"document_number": "El documento es obligatorio."}
            )
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Entrada #{self.pk}"


class WaitlistLog(BaseModel):
    entry = models.ForeignKey(
        WaitlistEntry,
        on_delete=models.PROTECT,
        related_name="logs",
    )
    event_type = models.CharField(max_length=20, choices=WaitlistEventType.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="waitlist_logs",
    )
    detail = models.TextField()

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = (
            models.Index(
                fields=("entry", "created_at"),
                name="waitlog_entry_created_idx",
            ),
        )

    def __str__(self):
        return f"Evento de lista #{self.pk}"
