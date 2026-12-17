import asyncio
import hashlib
import json
import logging
from datetime import timedelta
from unittest.mock import Mock

import pytest
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator
from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.choices import UserRole
from apps.beds.choices import BedStatus
from apps.beds.models import Bed
from apps.core import events
from apps.notifications import consumers
from apps.notifications.catalog import NOTIFICATION_TEMPLATES
from apps.notifications.choices import NotificationEventType
from apps.notifications.consumers import _consume_ticket
from apps.notifications.events import (
    handle_domain_event,
    role_group_name,
)
from apps.notifications.models import Notification, NotificationRead, WebSocketTicket
from apps.notifications.services import create_websocket_ticket
from apps.waitlist.choices import Severity
from apps.waitlist.services import register_entry


@pytest.fixture
def notification_bed(db):
    return Bed.objects.create(
        code="N-01",
        ward="Sala ficticia",
        status=BedStatus.DISPONIBLE,
        is_active=True,
    )


def test_notification_handler_is_registered_when_apps_start():
    assert handle_domain_event in events._event_handlers


@pytest.mark.django_db(transaction=True)
def test_ticket_is_stored_as_hash_and_consumed_once(notification_user_factory):
    user = notification_user_factory(UserRole.MEDICO)
    ticket, expires_at = create_websocket_ticket(user=user)
    stored = WebSocketTicket.objects.get(user=user)

    assert stored.token_hash == hashlib.sha256(ticket.encode("ascii")).hexdigest()
    assert ticket not in stored.token_hash
    assert stored.used_at is None
    assert timedelta(seconds=29) <= expires_at - timezone.now() <= timedelta(seconds=30)
    assert async_to_sync(_consume_ticket)(ticket) == (user.pk, UserRole.MEDICO)
    assert async_to_sync(_consume_ticket)(ticket) is None
    stored.refresh_from_db()
    assert stored.used_at is not None


@pytest.mark.django_db(transaction=True)
def test_ticket_cannot_be_consumed_after_expiration(notification_user_factory):
    user = notification_user_factory(UserRole.ADMINISTRADOR)
    ticket, _ = create_websocket_ticket(user=user)
    WebSocketTicket.objects.filter(user=user).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )

    assert async_to_sync(_consume_ticket)(ticket) is None
    assert WebSocketTicket.objects.get(user=user).used_at is None


@pytest.mark.parametrize(
    "ticket",
    ("a" * 42, "a" * 44, "!" * 43, "á" * 43),
)
def test_malformed_ticket_is_rejected_without_database_lookup(monkeypatch, ticket):
    unexpected_query = Mock(side_effect=AssertionError("No debe consultar la base."))
    monkeypatch.setattr(WebSocketTicket.objects, "filter", unexpected_query)

    assert async_to_sync(_consume_ticket)(ticket) is None
    unexpected_query.assert_not_called()


@pytest.mark.django_db
def test_all_roles_can_list_notifications_and_request_tickets(
    notification_user_factory,
):
    client = APIClient()

    for role in UserRole.values:
        user = notification_user_factory(role)
        client.force_authenticate(user=user)

        assert client.get("/api/notifications/").status_code == 200
        response = client.post("/api/notifications/ws-ticket/", {}, format="json")

        assert response.status_code == 201
        assert set(response.data) == {"ticket", "expires_at"}
        assert WebSocketTicket.objects.filter(user=user).exists()


@pytest.mark.django_db
def test_websocket_ticket_rate_limit_is_ten_per_minute_per_user(
    notification_user_factory,
):
    cache.clear()
    user = notification_user_factory(UserRole.MEDICO)
    another_user = notification_user_factory(
        UserRole.ADMINISTRADOR,
        username="ticket-throttle-other-user",
    )
    client = APIClient()
    client.force_authenticate(user=user)

    responses = [
        client.post("/api/notifications/ws-ticket/", {}, format="json")
        for _ in range(11)
    ]

    assert [response.status_code for response in responses] == [201] * 10 + [429]
    assert "10 tickets WebSocket por minuto" in responses[-1].data["detail"]
    assert WebSocketTicket.objects.filter(user=user).count() == 10

    client.force_authenticate(user=another_user)
    assert client.post(
        "/api/notifications/ws-ticket/",
        {},
        format="json",
    ).status_code == 201


@pytest.mark.django_db
def test_issuing_ticket_removes_only_that_users_expired_tickets(
    notification_user_factory,
):
    user = notification_user_factory(UserRole.MEDICO)
    other_user = notification_user_factory(
        UserRole.ADMINISTRADOR,
        username="ticket-cleanup-other-user",
    )
    old_user_ticket, _ = create_websocket_ticket(user=user)
    other_ticket, _ = create_websocket_ticket(user=other_user)
    retained_ticket, _ = create_websocket_ticket(user=user)
    now = timezone.now()
    WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(old_user_ticket.encode("ascii")).hexdigest(),
    ).update(expires_at=now - timedelta(seconds=1))
    WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(other_ticket.encode("ascii")).hexdigest(),
    ).update(expires_at=now - timedelta(seconds=1))

    new_ticket, _ = create_websocket_ticket(user=user)

    assert not WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(old_user_ticket.encode("ascii")).hexdigest(),
    ).exists()
    assert WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(other_ticket.encode("ascii")).hexdigest(),
    ).exists()
    assert WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(retained_ticket.encode("ascii")).hexdigest(),
    ).exists()
    assert WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(new_ticket.encode("ascii")).hexdigest(),
    ).exists()


@pytest.mark.django_db
def test_list_returns_at_most_fifty_and_counts_unread_notifications(
    notification_user_factory,
):
    user = notification_user_factory(UserRole.MEDICO)
    Notification.objects.bulk_create(
        [
            Notification(
                event_type=NotificationEventType.CRITICAL_WAITLIST_ENTRY,
                recipient_role=UserRole.MEDICO,
                message="Nuevo paciente crítico en lista de espera",
            )
            for _ in range(55)
        ]
    )
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.get("/api/notifications/")

    assert response.status_code == 200
    assert len(response.data["results"]) == 50
    assert response.data["unread_count"] == 55


@pytest.mark.django_db
def test_notification_endpoints_require_authentication():
    client = APIClient()

    assert client.get("/api/notifications/").status_code == 401
    assert client.post("/api/notifications/ws-ticket/", {}, format="json").status_code == 401


@pytest.mark.django_db
def test_inactive_user_cannot_use_notification_api_or_ticket(
    notification_user_factory,
):
    user = notification_user_factory(UserRole.MEDICO)
    access_token = str(AccessToken.for_user(user))
    user.is_active = False
    user.save(update_fields=("is_active",))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")

    assert client.get("/api/notifications/").status_code == 401
    assert client.post("/api/notifications/ws-ticket/", {}, format="json").status_code == 401


@pytest.mark.django_db
def test_notification_list_has_role_scoped_read_status_and_unread_count(
    notification_user_factory,
    notification_bed,
):
    administrator = notification_user_factory(UserRole.ADMINISTRADOR)
    another_administrator = notification_user_factory(
        UserRole.ADMINISTRADOR,
        username="second-admin",
    )
    nurse = notification_user_factory(UserRole.ENFERMERIA)
    admin_notification = Notification.objects.create(
        event_type=NotificationEventType.BED_AVAILABLE,
        recipient_role=UserRole.ADMINISTRADOR,
        message="La cama N-01 está disponible",
        bed=notification_bed,
    )
    Notification.objects.create(
        event_type=NotificationEventType.BED_AVAILABLE,
        recipient_role=UserRole.ENFERMERIA,
        message="La cama N-01 está disponible",
        bed=notification_bed,
    )
    NotificationRead.objects.create(
        user=administrator,
        notification=admin_notification,
    )
    client = APIClient()
    client.force_authenticate(user=administrator)

    response = client.get("/api/notifications/")

    assert response.status_code == 200
    assert response.data["unread_count"] == 0
    assert len(response.data["results"]) == 1
    result = response.data["results"][0]
    assert {
        key: result[key]
        for key in (
            "id",
            "event_type",
            "message",
            "bed_id",
            "bed_code",
            "destination",
            "is_read",
        )
    } == {
        "id": admin_notification.pk,
        "event_type": NotificationEventType.BED_AVAILABLE,
        "message": "La cama N-01 está disponible",
        "bed_id": notification_bed.pk,
        "bed_code": "N-01",
        "destination": "/beds",
        "is_read": True,
    }
    assert parse_datetime(result["created_at"]) == admin_notification.created_at

    client.force_authenticate(user=another_administrator)
    assert client.get("/api/notifications/").data["unread_count"] == 1
    client.force_authenticate(user=nurse)
    assert client.get("/api/notifications/").data["results"][0]["id"] != (
        admin_notification.pk
    )


@pytest.mark.django_db
def test_read_actions_are_idempotent_and_role_scoped(
    notification_user_factory,
):
    administrator = notification_user_factory(UserRole.ADMINISTRADOR)
    nurse = notification_user_factory(UserRole.ENFERMERIA)
    notifications = [
        Notification.objects.create(
            event_type=NotificationEventType.CRITICAL_WAITLIST_ENTRY,
            recipient_role=UserRole.ADMINISTRADOR,
            message="Nuevo paciente crítico en lista de espera",
        )
        for _ in range(2)
    ]
    client = APIClient()
    client.force_authenticate(user=administrator)

    assert client.post(
        f"/api/notifications/{notifications[0].pk}/read/",
        {},
        format="json",
    ).status_code == 200
    assert client.post(
        f"/api/notifications/{notifications[0].pk}/read/",
        {},
        format="json",
    ).status_code == 200
    assert NotificationRead.objects.filter(
        user=administrator,
        notification=notifications[0],
    ).count() == 1
    assert client.post("/api/notifications/read-all/", {}, format="json").data == {
        "marked_read": 1,
    }
    assert client.post("/api/notifications/read-all/", {}, format="json").data == {
        "marked_read": 0,
    }

    client.force_authenticate(user=nurse)
    assert client.post(
        f"/api/notifications/{notifications[0].pk}/read/",
        {},
        format="json",
    ).status_code == 404


@pytest.mark.django_db
def test_notification_templates_are_persisted_per_recipient_role_and_safe(
    monkeypatch,
    notification_bed,
):
    delivered = []
    monkeypatch.setattr(
        "apps.notifications.events._send_to_role",
        lambda **kwargs: delivered.append(kwargs),
    )

    handle_domain_event(
        {
            "type": "bed.status_changed",
            "payload": {
                "bed_id": notification_bed.pk,
                "bed_code": notification_bed.code,
                "status": BedStatus.DISPONIBLE,
            },
        }
    )

    stored = list(Notification.objects.order_by("recipient_role"))
    assert [item.recipient_role for item in stored] == [
        UserRole.ADMINISTRADOR,
        UserRole.ENFERMERIA,
        UserRole.MEDICO,
    ]
    notification_messages = [
        item["message"]["notification"]
        for item in delivered
        if item["message"]["type"] == "notifications.notification"
    ]
    assert len(notification_messages) == 3
    assert all(
        item["message"] == "La cama N-01 está disponible"
        and item["destination"] == "/beds"
        for item in notification_messages
    )
    serialized = json.dumps(notification_messages, ensure_ascii=False).lower()
    assert all(
        forbidden not in serialized
        for forbidden in (
            "nombre",
            "documento",
            "motivo",
            "resultado",
            "notas",
            "indicaciones",
        )
    )
    refresh_messages = [
        item["message"]
        for item in delivered
        if item["message"]["type"] == "notifications.refresh"
    ]
    assert len(refresh_messages) == len(UserRole.values)
    assert all(
        message == {"type": "notifications.refresh", "topic": "beds"}
        for message in refresh_messages
    )


@pytest.mark.django_db
def test_urgent_lab_template_uses_only_fixed_text_and_bed_code(
    monkeypatch,
    notification_bed,
):
    delivered = []
    monkeypatch.setattr(
        "apps.notifications.events._send_to_role",
        lambda **kwargs: delivered.append(kwargs),
    )

    handle_domain_event(
        {
            "type": "lab.request_created",
            "payload": {
                "bed_id": notification_bed.pk,
                "bed_code": notification_bed.code,
                "priority": "urgente",
                "notes": "No se debe propagar.",
            },
        }
    )

    notification = Notification.objects.get()
    assert notification.message == "Nueva solicitud urgente de laboratorio para cama N-01"
    assert notification.recipient_role == UserRole.LABORATORIO
    assert "No se debe propagar" not in json.dumps(delivered, ensure_ascii=False)
    assert NOTIFICATION_TEMPLATES[NotificationEventType.LAB_REQUEST_CREATED]["route"] == "/lab"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("domain_event", "payload", "notification_type", "role", "message", "route"),
    (
        (
            "bed.status_changed",
            "en_limpieza",
            NotificationEventType.BED_CLEANING,
            UserRole.LIMPIEZA,
            "La cama N-01 está en limpieza",
            "/tasks",
        ),
        (
            "bed.status_changed",
            "en_mantenimiento",
            NotificationEventType.BED_MAINTENANCE,
            UserRole.MANTENIMIENTO,
            "La cama N-01 requiere mantenimiento",
            "/tasks",
        ),
        (
            "lab.result_recorded",
            None,
            NotificationEventType.LAB_RESULT_RECORDED,
            UserRole.MEDICO,
            "Resultado de laboratorio cargado para cama N-01",
            "/beds/{bed_id}/patient",
        ),
        (
            "clinical.indication_created",
            None,
            NotificationEventType.CLINICAL_INDICATION_CREATED,
            UserRole.ENFERMERIA,
            "Nueva indicación médica para cama N-01",
            "/beds/{bed_id}/patient",
        ),
    ),
)
def test_fixed_templates_and_destinations_for_operational_events(
    monkeypatch,
    notification_bed,
    domain_event,
    payload,
    notification_type,
    role,
    message,
    route,
):
    delivered = []
    monkeypatch.setattr(
        "apps.notifications.events._send_to_role",
        lambda **kwargs: delivered.append(kwargs),
    )
    event_payload = {
        "bed_id": notification_bed.pk,
        "bed_code": notification_bed.code,
        "result_text": "No propagar resultados.",
        "notes": "No propagar notas.",
        "drug": "No propagar indicaciones.",
    }
    if payload is not None:
        event_payload["status"] = payload

    handle_domain_event({"type": domain_event, "payload": event_payload})

    notification = Notification.objects.get()
    wire_message = next(
        item["message"]["notification"]
        for item in delivered
        if item["message"]["type"] == "notifications.notification"
    )
    assert notification.event_type == notification_type
    assert notification.recipient_role == role
    assert notification.message == message
    expected_route = route.format(bed_id=notification_bed.pk)
    assert wire_message["destination"] == expected_route
    serialized = json.dumps(wire_message, ensure_ascii=False).lower()
    assert all(
        forbidden not in serialized
        for forbidden in ("resultado no", "propagar resultados", "propagar notas", "propagar indicaciones")
    )


@pytest.mark.django_db
def test_critical_waitlist_template_is_exact_and_has_no_bed_reference(monkeypatch):
    delivered = []
    monkeypatch.setattr(
        "apps.notifications.events._send_to_role",
        lambda **kwargs: delivered.append(kwargs),
    )

    handle_domain_event(
        {
            "type": "waitlist.critical_registered",
            "payload": {},
        }
    )

    critical = Notification.objects.filter(
        event_type=NotificationEventType.CRITICAL_WAITLIST_ENTRY,
    )
    assert critical.count() == 2
    assert set(critical.values_list("message", flat=True)) == {
        "Nuevo paciente crítico en lista de espera",
    }
    assert all(item.bed_id is None for item in critical)
    assert {
        item["role"]
        for item in delivered
        if item["message"]["type"] == "notifications.notification"
    } == {UserRole.ADMINISTRADOR, UserRole.MEDICO}


@pytest.mark.django_db
def test_task_event_only_sends_ephemeral_signal(monkeypatch):
    delivered = []
    monkeypatch.setattr(
        "apps.notifications.events._send_to_role",
        lambda **kwargs: delivered.append(kwargs),
    )

    handle_domain_event(
        {
            "type": "housekeeping.task_changed",
            "payload": {
                "task_id": 81,
                "bed_id": 7,
                "bed_code": "B-07",
                "reason": "No debe llegar al cliente.",
            },
        }
    )

    assert Notification.objects.count() == 0
    assert {item["role"] for item in delivered} == set(
        (
            UserRole.LIMPIEZA,
            UserRole.MANTENIMIENTO,
            UserRole.ADMINISTRADOR,
        )
    )
    assert all(
        item["message"] == {"type": "notifications.refresh", "topic": "tasks"}
        for item in delivered
    )


@pytest.mark.django_db
def test_persistence_failure_does_not_send_notification_but_still_refreshes(
    monkeypatch,
    notification_bed,
):
    delivered = []
    monkeypatch.setattr(
        "apps.notifications.events._send_to_role",
        lambda **kwargs: delivered.append(kwargs),
    )
    monkeypatch.setattr(
        Notification.objects,
        "create",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("private data")),
    )

    handle_domain_event(
        {
            "type": "lab.request_created",
            "payload": {
                "bed_id": notification_bed.pk,
                "bed_code": notification_bed.code,
                "priority": "rutina",
            },
        }
    )

    assert Notification.objects.count() == 0
    assert all(
        item["message"]["type"] == "notifications.refresh"
        for item in delivered
    )


@pytest.mark.django_db
def test_domain_notification_is_created_only_after_commit_and_not_on_rollback(
    django_capture_on_commit_callbacks,
    notification_user_factory,
):
    administrator = notification_user_factory(UserRole.ADMINISTRADOR)

    with django_capture_on_commit_callbacks(execute=True):
        entry = register_entry(
            actor=administrator,
            data={
                "full_name": "Paciente Ficticio Crítico",
                "document_number": "TEST-CRITICAL-01",
                "age": 60,
                "reason": "Motivo ficticio.",
                "severity": Severity.CRITICO,
            },
        )
        assert Notification.objects.count() == 0

    critical = Notification.objects.filter(
        event_type=NotificationEventType.CRITICAL_WAITLIST_ENTRY,
    )
    assert entry.pk is not None
    assert critical.count() == 2
    assert set(critical.values_list("recipient_role", flat=True)) == {
        UserRole.ADMINISTRADOR,
        UserRole.MEDICO,
    }
    assert set(critical.values_list("message", flat=True)) == {
        "Nuevo paciente crítico en lista de espera",
    }


@pytest.mark.django_db(transaction=True)
def test_waitlist_rollback_does_not_persist_notifications(
    django_capture_on_commit_callbacks,
    notification_user_factory,
):
    administrator = notification_user_factory(UserRole.ADMINISTRADOR)

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        with pytest.raises(RuntimeError):
            with transaction.atomic():
                register_entry(
                    actor=administrator,
                    data={
                        "full_name": "Paciente Ficticio de Prueba",
                        "document_number": "TEST-ROLLBACK-01",
                        "age": 60,
                        "reason": "Motivo ficticio.",
                        "severity": Severity.CRITICO,
                    },
                )
                raise RuntimeError("Rollback esperado.")

    assert callbacks == []
    assert Notification.objects.count() == 0


@pytest.mark.django_db
def test_notification_purge_is_idempotent_and_removes_expired_tickets(
    notification_user_factory,
    capsys,
):
    user = notification_user_factory(UserRole.MEDICO)
    old_notification = Notification.objects.create(
        event_type=NotificationEventType.CRITICAL_WAITLIST_ENTRY,
        recipient_role=UserRole.MEDICO,
        message="Nuevo paciente crítico en lista de espera",
    )
    Notification.objects.filter(pk=old_notification.pk).update(
        created_at=timezone.now() - timedelta(days=31)
    )
    expired_ticket, _ = create_websocket_ticket(user=user)
    recent_expired_ticket, _ = create_websocket_ticket(
        user=notification_user_factory(
            UserRole.ENFERMERIA,
            username="purge-recent-ticket-user",
        ),
    )
    WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(expired_ticket.encode()).hexdigest()
    ).update(expires_at=timezone.now() - timedelta(days=1, seconds=1))
    WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(recent_expired_ticket.encode()).hexdigest()
    ).update(expires_at=timezone.now() - timedelta(hours=1))

    call_command("purge_notifications")
    call_command("purge_notifications")

    assert not Notification.objects.filter(pk=old_notification.pk).exists()
    assert not WebSocketTicket.objects.filter(user=user).exists()
    assert WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(recent_expired_ticket.encode()).hexdigest()
    ).exists()
    assert "Notificaciones eliminadas: 0" in capsys.readouterr().out


@pytest.mark.django_db
def test_notification_db_constraints_reject_invalid_role_type_and_empty_message(
    notification_bed,
):
    with pytest.raises(IntegrityError), transaction.atomic():
        Notification.objects.bulk_create(
            [
                Notification(
                    event_type="unknown",
                    recipient_role=UserRole.ADMINISTRADOR,
                    message="Texto",
                    bed=notification_bed,
                )
            ]
        )

    with pytest.raises(IntegrityError), transaction.atomic():
        Notification.objects.bulk_create(
            [
                Notification(
                    event_type=NotificationEventType.BED_AVAILABLE,
                    recipient_role="unknown",
                    message="Texto",
                    bed=notification_bed,
                )
            ]
        )

    with pytest.raises(IntegrityError), transaction.atomic():
        Notification.objects.bulk_create(
            [
                Notification(
                    event_type=NotificationEventType.BED_AVAILABLE,
                    recipient_role=UserRole.ADMINISTRADOR,
                    message="   ",
                    bed=notification_bed,
                )
            ]
        )


@pytest.mark.django_db(transaction=True)
def test_websocket_consumer_authenticates_ticket_and_serializes_role_messages(
    notification_user_factory,
):
    user = notification_user_factory(UserRole.ADMINISTRADOR)
    ticket, _ = create_websocket_ticket(user=user)

    async def run():
        from config.asgi import application

        communicator = WebsocketCommunicator(
            application,
            f"/ws/notifications/?ticket={ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        connected, _ = await communicator.connect()
        assert connected
        layer = get_channel_layer()
        await layer.group_send(
            role_group_name(UserRole.ADMINISTRADOR),
            {
                "type": "notifications.notification",
                "notification": {
                    "id": 13,
                    "event_type": NotificationEventType.BED_AVAILABLE,
                    "message": "La cama N-01 está disponible",
                    "bed_id": 1,
                    "bed_code": "N-01",
                    "destination": "/beds",
                    "created_at": "2026-01-02T03:04:05Z",
                    "is_read": False,
                },
            },
        )
        assert await communicator.receive_json_from() == {
            "type": "notification",
            "notification": {
                "id": 13,
                "event_type": NotificationEventType.BED_AVAILABLE,
                "message": "La cama N-01 está disponible",
                "bed_id": 1,
                "bed_code": "N-01",
                "destination": "/beds",
                "created_at": "2026-01-02T03:04:05Z",
                "is_read": False,
            },
        }
        await layer.group_send(
            role_group_name(UserRole.ADMINISTRADOR),
            {"type": "notifications.refresh", "topic": "beds"},
        )
        assert await communicator.receive_json_from() == {
            "type": "refresh",
            "topic": "beds",
        }
        await communicator.disconnect()

    async_to_sync(run)()


@pytest.mark.django_db(transaction=True)
def test_websocket_group_delivers_only_to_the_recipient_role(
    notification_user_factory,
):
    administrator = notification_user_factory(UserRole.ADMINISTRADOR)
    nurse = notification_user_factory(UserRole.ENFERMERIA)
    admin_ticket, _ = create_websocket_ticket(user=administrator)
    nurse_ticket, _ = create_websocket_ticket(user=nurse)

    async def run():
        from config.asgi import application

        communicators = []
        for ticket in (admin_ticket, nurse_ticket):
            communicator = WebsocketCommunicator(
                application,
                f"/ws/notifications/?ticket={ticket}",
                headers=[(b"origin", b"http://localhost:5173")],
            )
            connected, _ = await communicator.connect()
            assert connected
            communicators.append(communicator)

        await get_channel_layer().group_send(
            role_group_name(UserRole.ADMINISTRADOR),
            {"type": "notifications.refresh", "topic": "beds"},
        )
        assert await communicators[0].receive_json_from() == {
            "type": "refresh",
            "topic": "beds",
        }
        assert await communicators[1].receive_nothing(timeout=0.01)
        for communicator in communicators:
            await communicator.disconnect()

    async_to_sync(run)()


def test_websocket_rejects_reused_ticket_and_invalid_origin(
    notification_user_factory,
):
    user = notification_user_factory(UserRole.MEDICO)
    ticket, _ = create_websocket_ticket(user=user)
    second_ticket, _ = create_websocket_ticket(user=user)

    async def run():
        from config.asgi import application

        allowed = WebsocketCommunicator(
            application,
            f"/ws/notifications/?ticket={ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        connected, _ = await allowed.connect()
        assert connected
        await allowed.disconnect()

        reused = WebsocketCommunicator(
            application,
            f"/ws/notifications/?ticket={ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        connected, _ = await reused.connect()
        assert not connected

        no_origin = WebsocketCommunicator(
            application,
            f"/ws/notifications/?ticket={second_ticket}",
        )
        connected, _ = await no_origin.connect()
        assert not connected

        wrong_origin = WebsocketCommunicator(
            application,
            f"/ws/notifications/?ticket={second_ticket}",
            headers=[(b"origin", b"http://localhost:5174")],
        )
        connected, _ = await wrong_origin.connect()
        assert not connected

    async_to_sync(run)()


@pytest.mark.django_db(transaction=True)
def test_fourth_websocket_closes_oldest_connection(notification_user_factory):
    assert consumers.MAX_CONNECTIONS_PER_USER == 3
    user = notification_user_factory(UserRole.ADMINISTRADOR)
    tickets = [create_websocket_ticket(user=user)[0] for _ in range(4)]

    async def run():
        from config.asgi import application

        communicators = []
        for ticket in tickets:
            communicator = WebsocketCommunicator(
                application,
                f"/ws/notifications/?ticket={ticket}",
                headers=[(b"origin", b"http://localhost:5173")],
            )
            connected, _ = await communicator.connect()
            assert connected
            communicators.append(communicator)

        closed = await asyncio.wait_for(
            communicators[0].receive_output(),
            timeout=1,
        )
        assert closed["type"] == "websocket.close"
        assert closed["code"] == 4008
        await communicators[0].disconnect()
        for communicator in communicators[1:]:
            await communicator.disconnect()

    async_to_sync(run)()


@pytest.mark.django_db(transaction=True)
def test_websocket_revalidates_user_role(notification_user_factory, monkeypatch):
    assert consumers.ROLE_REVALIDATION_INTERVAL_SECONDS == 5 * 60
    user = notification_user_factory(UserRole.MEDICO)
    ticket, _ = create_websocket_ticket(user=user)
    monkeypatch.setattr(consumers, "ROLE_REVALIDATION_INTERVAL_SECONDS", 0.01)

    async def run():
        from config.asgi import application

        communicator = WebsocketCommunicator(
            application,
            f"/ws/notifications/?ticket={ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        connected, _ = await communicator.connect()
        assert connected
        await asyncio.sleep(0.02)
        from channels.db import database_sync_to_async

        await database_sync_to_async(
            lambda: type(user).objects.filter(pk=user.pk).update(role=UserRole.LABORATORIO)
        )()
        closed = await asyncio.wait_for(
            communicator.receive_output(),
            timeout=1,
        )
        assert closed["type"] == "websocket.close"
        assert closed["code"] == 4403
        await communicator.disconnect()

    async_to_sync(run)()


@pytest.mark.django_db(transaction=True)
def test_websocket_closes_after_maximum_lifetime(notification_user_factory, monkeypatch):
    assert consumers.MAX_CONNECTION_AGE_SECONDS == 30 * 60
    user = notification_user_factory(UserRole.MEDICO)
    ticket, _ = create_websocket_ticket(user=user)
    monkeypatch.setattr(consumers, "MAX_CONNECTION_AGE_SECONDS", 0.02)
    monkeypatch.setattr(consumers, "ROLE_REVALIDATION_INTERVAL_SECONDS", 1)

    async def run():
        from config.asgi import application

        communicator = WebsocketCommunicator(
            application,
            f"/ws/notifications/?ticket={ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        connected, _ = await communicator.connect()
        assert connected
        closed = await asyncio.wait_for(
            communicator.receive_output(),
            timeout=1,
        )
        assert closed["type"] == "websocket.close"
        assert closed["code"] == 4408
        await communicator.disconnect()

    async_to_sync(run)()


@pytest.mark.django_db
def test_notification_handler_logs_delivery_failures_without_payload(
    caplog,
    monkeypatch,
    notification_bed,
):
    class BrokenChannelLayer:
        async def group_send(self, group, message):
            raise RuntimeError("private note")

    monkeypatch.setattr(
        "apps.notifications.events.get_channel_layer",
        lambda: BrokenChannelLayer(),
    )

    with caplog.at_level(logging.ERROR, logger="apps.notifications.events"):
        handle_domain_event(
            {
                "type": "bed.status_changed",
                "payload": {
                    "bed_id": notification_bed.pk,
                    "bed_code": notification_bed.code,
                    "status": BedStatus.EN_LIMPIEZA,
                },
            }
        )

    assert Notification.objects.filter(
        event_type=NotificationEventType.BED_CLEANING,
    ).count() == 1
    assert "bed.cleaning" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "private note" not in caplog.text
