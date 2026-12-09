from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower

from apps.beds.choices import BedStatus
from apps.core.models import BaseModel


def normalize_bed_code(value):
    return value.strip().upper()


class Bed(BaseModel):
    code = models.CharField(max_length=20)
    ward = models.CharField(max_length=100)
    status = models.CharField(
        max_length=20,
        choices=BedStatus.choices,
        default=BedStatus.DISPONIBLE,
    )
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ("ward", "code")
        indexes = (
            models.Index(fields=("status", "is_active"), name="beds_status_active_idx"),
            models.Index(fields=("ward",), name="beds_ward_idx"),
        )
        constraints = (
            models.UniqueConstraint(
                Lower("code"),
                name="beds_code_ci_unique",
            ),
        )

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        writes_code = (
            self._state.adding
            or update_fields is None
            or "code" in update_fields
        )
        if self.code and writes_code:
            self.code = normalize_bed_code(self.code)
        if self.ward:
            self.ward = self.ward.strip()
        if not self.code:
            raise ValidationError({"code": "El código es obligatorio."})
        if not self.ward:
            raise ValidationError({"ward": "La sala es obligatoria."})
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.code


class BedStatusLog(BaseModel):
    bed = models.ForeignKey(
        Bed,
        on_delete=models.PROTECT,
        related_name="status_logs",
    )
    previous_status = models.CharField(
        max_length=20,
        choices=BedStatus.choices,
        null=True,
        blank=True,
    )
    new_status = models.CharField(max_length=20, choices=BedStatus.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bed_status_logs",
    )
    comment = models.TextField(blank=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = (
            models.Index(
                fields=("bed", "created_at"),
                name="beds_log_bed_created_idx",
            ),
        )

    def __str__(self):
        return f"{self.bed.code}: {self.previous_status} -> {self.new_status}"
