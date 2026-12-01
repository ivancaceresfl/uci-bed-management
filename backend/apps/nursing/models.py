from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from django.db.models import F, Q

from apps.clinical.models import MedicationOrder
from apps.core.models import BaseModel
from apps.nursing.choices import MedicationAdministrationStatus
from apps.waitlist.models import WaitlistEntry


class VitalSigns(BaseModel):
    entry = models.ForeignKey(
        WaitlistEntry,
        on_delete=models.PROTECT,
        related_name="vital_signs",
    )
    systolic = models.PositiveSmallIntegerField()
    diastolic = models.PositiveSmallIntegerField()
    heart_rate = models.PositiveSmallIntegerField()
    respiratory_rate = models.PositiveSmallIntegerField()
    oxygen_saturation = models.PositiveSmallIntegerField()
    temperature_c = models.DecimalField(max_digits=3, decimal_places=1)
    recorded_at = models.DateTimeField()
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="vital_signs_recorded",
    )

    class Meta:
        ordering = ("-recorded_at", "-pk")
        indexes = (
            models.Index(
                fields=("entry", "recorded_at"),
                name="nurse_vitals_entry_time_ix",
            ),
        )
        constraints = (
            models.CheckConstraint(
                condition=Q(systolic__gte=50, systolic__lte=260),
                name="nurse_vitals_systolic_range_ck",
            ),
            models.CheckConstraint(
                condition=Q(
                    diastolic__gte=30,
                    diastolic__lte=160,
                )
                & Q(diastolic__lt=F("systolic")),
                name="nurse_vitals_diastolic_range_ck",
            ),
            models.CheckConstraint(
                condition=Q(heart_rate__gte=20, heart_rate__lte=250),
                name="nurse_vitals_heart_rate_range_ck",
            ),
            models.CheckConstraint(
                condition=Q(respiratory_rate__gte=4, respiratory_rate__lte=80),
                name="nurse_vitals_respiratory_range_ck",
            ),
            models.CheckConstraint(
                condition=Q(oxygen_saturation__gte=50, oxygen_saturation__lte=100),
                name="nurse_vitals_saturation_range_ck",
            ),
            models.CheckConstraint(
                condition=Q(temperature_c__gte=30, temperature_c__lte=43),
                name="nurse_vitals_temperature_range_ck",
            ),
        )

    def clean(self):
        bounds = {
            "systolic": (50, 260),
            "diastolic": (30, 160),
            "heart_rate": (20, 250),
            "respiratory_rate": (4, 80),
            "oxygen_saturation": (50, 100),
            "temperature_c": (30, 43),
        }
        errors = {}
        for field, (minimum, maximum) in bounds.items():
            value = getattr(self, field)
            if field == "temperature_c":
                try:
                    value = Decimal(str(value))
                except (InvalidOperation, TypeError, ValueError):
                    errors[field] = "La temperatura debe ser un número válido."
                    continue
            if value is None or not minimum <= value <= maximum:
                errors[field] = (
                    f"El valor debe estar entre {minimum} y {maximum}."
                )
        if (
            self.systolic is not None
            and self.diastolic is not None
            and self.diastolic >= self.systolic
        ):
            errors["diastolic"] = "La presión diastólica debe ser menor que la sistólica."
        if errors:
            raise DjangoValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Signos vitales #{self.pk}"


class MedicationAdministration(BaseModel):
    medication_order = models.ForeignKey(
        MedicationOrder,
        on_delete=models.PROTECT,
        related_name="administrations",
    )
    scheduled_for = models.DateTimeField()
    recorded_at = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=MedicationAdministrationStatus.choices,
    )
    omit_reason = models.CharField(max_length=200, blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="medication_administrations_recorded",
    )

    class Meta:
        ordering = ("-scheduled_for", "-pk")
        indexes = (
            models.Index(
                fields=("scheduled_for", "status"),
                name="nurse_admin_schedule_status_ix",
            ),
        )
        constraints = (
            models.UniqueConstraint(
                fields=("medication_order", "scheduled_for"),
                name="nurse_order_scheduled_dose_uq",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status=MedicationAdministrationStatus.OMITIDA)
                    & Q(omit_reason__regex=r"\S")
                )
                | (
                    Q(status=MedicationAdministrationStatus.ADMINISTRADA)
                    & Q(omit_reason="")
                ),
                name="nurse_admin_omit_reason_ck",
            ),
        )

    def clean(self):
        errors = {}
        if not isinstance(self.omit_reason, str):
            errors["omit_reason"] = "El motivo debe ser texto."
            self.omit_reason = ""
        else:
            self.omit_reason = self.omit_reason.strip()
        if self.status not in MedicationAdministrationStatus.values:
            errors["status"] = "El estado de administración no es válido."
        if len(self.omit_reason) > 200:
            errors["omit_reason"] = "El motivo no puede superar 200 caracteres."
        if (
            self.status == MedicationAdministrationStatus.OMITIDA
            and not self.omit_reason
        ):
            errors["omit_reason"] = "El motivo de omisión es obligatorio."
        if (
            self.status == MedicationAdministrationStatus.ADMINISTRADA
            and self.omit_reason
        ):
            errors["omit_reason"] = (
                "Una dosis administrada no debe incluir motivo de omisión."
            )
        if errors:
            raise DjangoValidationError(errors)

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"Administración de dosis #{self.pk}"
