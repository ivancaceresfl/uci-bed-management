from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.accounts.choices import UserRole
from apps.beds.models import Bed
from apps.core.models import BaseModel
from apps.notifications.choices import NotificationEventType


class Notification(BaseModel):
    event_type = models.CharField(
        max_length=40,
        choices=NotificationEventType.choices,
    )
    recipient_role = models.CharField(max_length=20, choices=UserRole.choices)
    message = models.CharField(max_length=200)
    bed = models.ForeignKey(
        Bed,
        on_delete=models.SET_NULL,
        related_name="notifications",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = (
            models.Index(
                fields=("recipient_role", "created_at"),
                name="notif_role_created_idx",
            ),
        )
        constraints = (
            models.CheckConstraint(
                condition=Q(event_type__in=NotificationEventType.values),
                name="notif_event_type_valid_ck",
            ),
            models.CheckConstraint(
                condition=Q(recipient_role__in=UserRole.values),
                name="notif_role_valid_ck",
            ),
            models.CheckConstraint(
                condition=Q(message__regex=r"\S"),
                name="notif_message_nonempty_ck",
            ),
        )

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Las notificaciones son inmutables.")
        if not self.message.strip():
            raise ValidationError({"message": "El mensaje no puede estar vacío."})
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Las notificaciones son inmutables.")

    def __str__(self):
        return f"Notificación #{self.pk}"


class NotificationRead(BaseModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_reads",
    )
    notification = models.ForeignKey(
        Notification,
        on_delete=models.CASCADE,
        related_name="reads",
    )

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=("user", "notification"),
                name="notif_read_user_notification_uq",
            ),
        )

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Las lecturas de notificaciones son inmutables.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Las lecturas de notificaciones son inmutables.")


class WebSocketTicket(BaseModel):
    token_hash = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="websocket_tickets",
    )
    expires_at = models.DateTimeField(db_index=True)
    used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Ticket WebSocket #{self.pk}"
