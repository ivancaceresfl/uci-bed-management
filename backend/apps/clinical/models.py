from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from django.db.models import Q

from apps.clinical.choices import (
    ClinicalEventType,
    MedicationOrderStatus,
    MedicationRoute,
)
from apps.core.models import BaseModel
from apps.waitlist.models import WaitlistEntry


def normalize_drug(value):
    return " ".join(value.split())


def drug_key(value):
    return normalize_drug(value).casefold()


def normalize_route(value):
    return "".join(value.split()).casefold()


class MedicationOrder(BaseModel):
    entry = models.ForeignKey(
        WaitlistEntry,
        on_delete=models.PROTECT,
        related_name="medication_orders",
    )
    drug = models.CharField(max_length=120)
    drug_key = models.CharField(max_length=120, editable=False)
    dose = models.CharField(max_length=100)
    route = models.CharField(max_length=20, choices=MedicationRoute.choices)
    frequency_hours = models.PositiveSmallIntegerField()
    start_at = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=MedicationOrderStatus.choices,
        default=MedicationOrderStatus.ACTIVA,
    )
    suspend_reason = models.CharField(max_length=200, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_medication_orders",
    )

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = (
            models.Index(
                fields=("entry", "status", "created_at"),
                name="clin_order_entry_status_ix",
            ),
        )
        constraints = (
            models.UniqueConstraint(
                fields=("entry", "drug_key", "route"),
                condition=Q(status=MedicationOrderStatus.ACTIVA),
                name="clin_active_drug_route_uq",
            ),
            models.CheckConstraint(
                condition=Q(frequency_hours__gte=1, frequency_hours__lte=24),
                name="clinical_order_frequency_range",
            ),
        )

    def clean(self):
        errors = {}
        if not isinstance(self.drug, str):
            errors["drug"] = "El fármaco debe ser texto."
            normalized_drug = ""
        else:
            normalized_drug = normalize_drug(self.drug)
        if not isinstance(self.dose, str):
            errors["dose"] = "La dosis debe ser texto."
            normalized_dose = ""
        else:
            normalized_dose = self.dose.strip()
        if not isinstance(self.suspend_reason, str):
            errors["suspend_reason"] = "El motivo debe ser texto."
            normalized_reason = ""
        else:
            normalized_reason = self.suspend_reason.strip()
        if not isinstance(self.route, str):
            errors["route"] = "La vía indicada no es válida."
            normalized_route = ""
        else:
            normalized_route = normalize_route(self.route)
        self.drug = normalized_drug
        self.drug_key = drug_key(normalized_drug)
        self.dose = normalized_dose
        self.suspend_reason = normalized_reason
        self.route = normalized_route
        if not self.drug:
            errors["drug"] = "El fármaco es obligatorio."
        if len(self.drug) > 120:
            errors["drug"] = "El fármaco no puede superar 120 caracteres."
        if not self.dose:
            errors["dose"] = "La dosis es obligatoria."
        if len(self.dose) > 100:
            errors["dose"] = "La dosis no puede superar 100 caracteres."
        if self.route not in MedicationRoute.values:
            errors["route"] = "La vía indicada no es válida."
        if self.status not in MedicationOrderStatus.values:
            errors["status"] = "El estado de la indicación no es válido."
        if (
            isinstance(self.frequency_hours, bool)
            or not isinstance(self.frequency_hours, int)
            or not 1 <= self.frequency_hours <= 24
        ):
            errors["frequency_hours"] = "La frecuencia debe estar entre 1 y 24 horas."
        if len(self.suspend_reason) > 200:
            errors["suspend_reason"] = "El motivo no puede superar 200 caracteres."
        if (
            self.status == MedicationOrderStatus.SUSPENDIDA
            and not self.suspend_reason
        ):
            errors["suspend_reason"] = "El motivo de suspensión es obligatorio."
        if errors:
            raise DjangoValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        if kwargs.get("update_fields") is not None:
            fields = set(kwargs["update_fields"])
            if "drug" in fields:
                fields.add("drug_key")
                kwargs["update_fields"] = fields
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Indicación #{self.pk}"


class MedicationOrderLog(BaseModel):
    order = models.ForeignKey(
        MedicationOrder,
        on_delete=models.PROTECT,
        related_name="events",
    )
    event_type = models.CharField(max_length=20, choices=ClinicalEventType.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="medication_order_events",
    )

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = (
            models.Index(
                fields=("order", "created_at"),
                name="clinical_event_order_idx",
            ),
        )

    def __str__(self):
        return f"Evento de indicación #{self.pk}"
