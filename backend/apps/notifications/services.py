import hashlib
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.notifications.models import NotificationRead, WebSocketTicket


WEBSOCKET_TICKET_TTL = timedelta(seconds=30)


def create_websocket_ticket(*, user):
    token = secrets.token_urlsafe(32)
    now = timezone.now()
    WebSocketTicket.objects.filter(
        user=user,
        expires_at__lte=now,
    ).delete()
    ticket = WebSocketTicket.objects.create(
        token_hash=hashlib.sha256(token.encode("ascii")).hexdigest(),
        user=user,
        expires_at=now + WEBSOCKET_TICKET_TTL,
    )
    return token, ticket.expires_at


def mark_notification_read(*, notification, user):
    _, created = NotificationRead.objects.get_or_create(
        notification=notification,
        user=user,
    )
    return created


def mark_all_notifications_read(*, notifications, user):
    notification_ids = list(notifications.values_list("pk", flat=True))
    with transaction.atomic():
        already_read = set(
            NotificationRead.objects.filter(
                user=user,
                notification_id__in=notification_ids,
            ).values_list("notification_id", flat=True)
        )
        unread_ids = set(notification_ids) - already_read
        reads = [
            NotificationRead(user=user, notification_id=notification_id)
            for notification_id in unread_ids
        ]
        NotificationRead.objects.bulk_create(reads, ignore_conflicts=True)
        return len(unread_ids)
