import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from apps.beds.choices import BedStatus
from apps.notifications.catalog import (
    NOTIFICATION_TEMPLATES,
    REFRESH_EVENT_TOPICS,
    notification_details,
)
from apps.notifications.choices import NotificationEventType
from apps.notifications.models import Notification
from apps.notifications.serializers import NotificationReadSerializer


logger = logging.getLogger(__name__)
ROLE_GROUP_PREFIX = "notifications.role."


def role_group_name(role):
    return f"{ROLE_GROUP_PREFIX}{role}"


def _record_failure(event_type, operation, error):
    logger.error(
        "Notification event %s %s failed: %s",
        event_type,
        operation,
        type(error).__name__,
    )


def _send_to_role(*, role, message, event_type, operation):
    try:
        channel_layer = get_channel_layer()
        if channel_layer is None:
            raise RuntimeError("Channel layer is not configured.")
        async_to_sync(channel_layer.group_send)(
            role_group_name(role),
            message,
        )
    except Exception as error:
        _record_failure(event_type, operation, error)


def _notification_payload(notification):
    return NotificationReadSerializer(notification).data


def _persist_notifications(*, event_type, payload):
    details = notification_details(event_type, payload)
    if details is None:
        return ()

    records = []
    try:
        with transaction.atomic():
            for role in details["roles"]:
                records.append(
                    Notification.objects.create(
                        event_type=event_type,
                        recipient_role=role,
                        message=details["message"],
                        bed_id=payload.get("bed_id"),
                    )
                )
    except Exception as error:
        _record_failure(event_type, "persistence", error)
        return ()
    return tuple(records)


def _publish_notifications(*, event_type, payload):
    records = _persist_notifications(event_type=event_type, payload=payload)
    for notification in records:
        try:
            message = {
                "type": "notifications.notification",
                "notification": _notification_payload(notification),
            }
        except Exception as error:
            _record_failure(event_type, "serialization", error)
            continue
        _send_to_role(
            role=notification.recipient_role,
            message=message,
            event_type=event_type,
            operation="delivery",
        )


def _notification_event_for_bed_status(status):
    return {
        BedStatus.EN_LIMPIEZA: NotificationEventType.BED_CLEANING,
        BedStatus.EN_MANTENIMIENTO: NotificationEventType.BED_MAINTENANCE,
        BedStatus.DISPONIBLE: NotificationEventType.BED_AVAILABLE,
    }.get(status)


def _publish_refresh_signals(event_type):
    for topic, roles in REFRESH_EVENT_TOPICS.get(event_type, ()):
        message = {
            "type": "notifications.refresh",
            "topic": topic,
        }
        for role in roles:
            _send_to_role(
                role=role,
                message=message,
                event_type=event_type,
                operation="refresh delivery",
            )


def handle_domain_event(event):
    event_type = event["type"]
    payload = event["payload"]
    try:
        if event_type == "bed.status_changed":
            notification_type = _notification_event_for_bed_status(
                payload.get("status")
            )
            if notification_type in NOTIFICATION_TEMPLATES:
                _publish_notifications(
                    event_type=notification_type,
                    payload=payload,
                )
        elif event_type in NOTIFICATION_TEMPLATES:
            _publish_notifications(event_type=event_type, payload=payload)
    except Exception as error:
        _record_failure(event_type, "handling", error)
    try:
        _publish_refresh_signals(event_type)
    except Exception as error:
        _record_failure(event_type, "refresh handling", error)
