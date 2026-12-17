import ast
import asyncio
import hashlib
import json
import logging
from datetime import timedelta
from pathlib import Path

import pytest
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.choices import UserRole
from apps.accounts.models import User
from apps.beds.choices import BedStatus
from apps.beds.models import Bed
from apps.clinical.choices import MedicationRoute
from apps.clinical.models import MedicationOrder
from apps.clinical.services import create_medication_order
from apps.core import events as core_events
from apps.lab.choices import LabExam, LabPriority
from apps.lab.services import create_lab_request, record_lab_result, take_lab_sample
from apps.notifications import consumers
from apps.notifications.choices import NotificationEventType
from apps.notifications.events import (
    handle_domain_event,
    role_group_name,
)
from apps.notifications.models import Notification, NotificationRead, WebSocketTicket
from apps.notifications.services import create_websocket_ticket
from apps.waitlist.choices import Severity
from apps.waitlist.models import WaitlistEntry
from apps.waitlist.services import register_entry


SENSITIVE_VALUES = (
    "SENSITIVE-NAME-7f6a",
    "SENSITIVE-DOCUMENT-98c1",
    "SENSITIVE-REASON-51d2",
    "SENSITIVE-RESULT-b3e0",
    "SENSITIVE-NOTES-6a41",
    "SENSITIVE-INDICATION-f28a",
)


@pytest.fixture
def notification_bed(db):
    return Bed.objects.create(
        code="N-01",
        ward="Sala ficticia",
        status=BedStatus.DISPONIBLE,
        is_active=True,
    )


NOTIFICATION_CONTRACT_CASES = (
    (
        "bed.status_changed",
        BedStatus.EN_LIMPIEZA,
        NotificationEventType.BED_CLEANING,
        (UserRole.LIMPIEZA,),
        "La cama N-01 está en limpieza",
        "/tasks",
    ),
    (
        "bed.status_changed",
        BedStatus.EN_MANTENIMIENTO,
        NotificationEventType.BED_MAINTENANCE,
        (UserRole.MANTENIMIENTO,),
        "La cama N-01 requiere mantenimiento",
        "/tasks",
    ),
    (
        "bed.status_changed",
        BedStatus.DISPONIBLE,
        NotificationEventType.BED_AVAILABLE,
        (
            UserRole.ADMINISTRADOR,
            UserRole.MEDICO,
            UserRole.ENFERMERIA,
        ),
        "La cama N-01 está disponible",
        "/beds",
    ),
    (
        "lab.request_created",
        None,
        NotificationEventType.LAB_REQUEST_CREATED,
        (UserRole.LABORATORIO,),
        "Nueva solicitud de laboratorio para cama N-01",
        "/lab",
    ),
    (
        "lab.request_created",
        "urgente",
        NotificationEventType.LAB_REQUEST_CREATED,
        (UserRole.LABORATORIO,),
        "Nueva solicitud urgente de laboratorio para cama N-01",
        "/lab",
    ),
    (
        "lab.result_recorded",
        None,
        NotificationEventType.LAB_RESULT_RECORDED,
        (UserRole.MEDICO,),
        "Resultado de laboratorio cargado para cama N-01",
        "/beds/{bed_id}/patient",
    ),
    (
        "clinical.indication_created",
        None,
        NotificationEventType.CLINICAL_INDICATION_CREATED,
        (UserRole.ENFERMERIA,),
        "Nueva indicación médica para cama N-01",
        "/beds/{bed_id}/patient",
    ),
    (
        "waitlist.critical_registered",
        None,
        NotificationEventType.CRITICAL_WAITLIST_ENTRY,
        (UserRole.ADMINISTRADOR, UserRole.MEDICO),
        "Nuevo paciente crítico en lista de espera",
        "/waitlist",
    ),
)


REFRESH_CONTRACT_CASES = (
    (
        "bed.status_changed",
        {"status": BedStatus.RESERVADA},
        (("beds", tuple(UserRole.values)),),
        (),
    ),
    (
        "waitlist.entry_changed",
        {},
        (("waitlist", (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)),),
        (),
    ),
    (
        "patient.discharged",
        {},
        (
            ("waitlist", (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)),
            ("clinical", (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)),
        ),
        (),
    ),
    (
        "clinical.indication_created",
        {},
        (("clinical", (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)),),
        (NotificationEventType.CLINICAL_INDICATION_CREATED,),
    ),
    (
        "housekeeping.task_changed",
        {},
        (
            (
                "tasks",
                (UserRole.LIMPIEZA, UserRole.MANTENIMIENTO, UserRole.ADMINISTRADOR),
            ),
        ),
        (),
    ),
    (
        "lab.request_created",
        {},
        (
            (
                "lab",
                (UserRole.LABORATORIO, UserRole.MEDICO, UserRole.ADMINISTRADOR),
            ),
        ),
        (NotificationEventType.LAB_REQUEST_CREATED,),
    ),
    (
        "lab.result_recorded",
        {},
        (
            (
                "lab",
                (UserRole.LABORATORIO, UserRole.MEDICO, UserRole.ADMINISTRADOR),
            ),
        ),
        (NotificationEventType.LAB_RESULT_RECORDED,),
    ),
    (
        "waitlist.critical_registered",
        {},
        (
            ("waitlist", (UserRole.ADMINISTRADOR, UserRole.MEDICO, UserRole.ENFERMERIA)),
        ),
        (NotificationEventType.CRITICAL_WAITLIST_ENTRY,),
    ),
)


@pytest.fixture
def capture_role_sends(monkeypatch):
    sent = []

    def record(*, role, message, event_type):
        sent.append(
            {
                "role": role,
                "message": message,
                "event_type": event_type,
            }
        )

    monkeypatch.setattr("apps.notifications.events._send_to_role", record)
    return sent


@pytest.mark.django_db
@pytest.mark.parametrize(
    (
        "domain_event",
        "event_value",
        "notification_type",
        "recipient_roles",
        "message",
        "destination",
    ),
    NOTIFICATION_CONTRACT_CASES,
)
def test_notification_contract_delivers_exact_text_only_to_expected_roles(
    notification_bed,
    capture_role_sends,
    domain_event,
    event_value,
    notification_type,
    recipient_roles,
    message,
    destination,
):
    payload = {
        "bed_id": notification_bed.pk,
        "bed_code": notification_bed.code,
        "priority": event_value if domain_event == "lab.request_created" else "rutina",
        "full_name": SENSITIVE_VALUES[0],
        "document_number": SENSITIVE_VALUES[1],
        "reason": SENSITIVE_VALUES[2],
        "result_text": SENSITIVE_VALUES[3],
        "notes": SENSITIVE_VALUES[4],
        "indication": SENSITIVE_VALUES[5],
        "drug": SENSITIVE_VALUES[5],
    }
    if domain_event == "bed.status_changed":
        payload["status"] = event_value
    elif domain_event == "waitlist.critical_registered":
        payload.pop("bed_id")
        payload.pop("bed_code")
    elif domain_event == "lab.request_created" and event_value is None:
        payload["priority"] = LabPriority.RUTINA
    elif domain_event == "lab.request_created":
        payload["priority"] = LabPriority.URGENTE

    handle_domain_event({"type": domain_event, "payload": payload})

    stored = list(
        Notification.objects.filter(event_type=notification_type)
        .order_by("recipient_role")
    )
    assert len(stored) == len(recipient_roles)
    assert {item.recipient_role for item in stored} == set(recipient_roles)
    assert {item.message for item in stored} == {message}

    wire_notifications = [
        item["message"]["notification"]
        for item in capture_role_sends
        if item["message"]["type"] == "notifications.notification"
    ]
    assert len(wire_notifications) == len(recipient_roles)
    assert {
        item["role"]
        for item in capture_role_sends
        if item["message"]["type"] == "notifications.notification"
    } == set(recipient_roles)
    expected_destination = destination.format(bed_id=notification_bed.pk)
    assert {item["destination"] for item in wire_notifications} == {
        expected_destination,
    }
    assert {item["message"] for item in wire_notifications} == {message}

    complete_serialization = json.dumps(
        [
            {
                **item,
                "serialized_message": item["message"],
            }
            for item in capture_role_sends
        ],
        ensure_ascii=False,
        default=str,
    ).casefold()
    for sensitive_value in SENSITIVE_VALUES:
        assert sensitive_value.casefold() not in complete_serialization
    for private_key in (
        "full_name",
        "document_number",
        "reason",
        "result_text",
        "notes",
        "indication",
        "drug",
    ):
        assert f'"{private_key}"' not in complete_serialization

    for role in UserRole.values:
        received = {
            item["role"]
            for item in capture_role_sends
            if item["message"]["type"] == "notifications.notification"
            and item["role"] == role
        }
        assert received == ({role} if role in recipient_roles else set())


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("domain_event", "extra_payload", "expected_topics", "persistent_types"),
    REFRESH_CONTRACT_CASES,
)
def test_refresh_signal_contract_has_exact_topic_and_no_persisted_signal(
    notification_bed,
    capture_role_sends,
    domain_event,
    extra_payload,
    expected_topics,
    persistent_types,
):
    payload = {
        "bed_id": notification_bed.pk,
        "bed_code": notification_bed.code,
        "priority": LabPriority.RUTINA,
        **extra_payload,
    }
    if domain_event == "bed.status_changed":
        payload.setdefault("status", BedStatus.RESERVADA)
    if domain_event == "waitlist.critical_registered":
        payload.pop("bed_id")
        payload.pop("bed_code")

    handle_domain_event({"type": domain_event, "payload": payload})

    refresh_messages = [
        item
        for item in capture_role_sends
        if item["message"]["type"] == "notifications.refresh"
    ]
    expected_pairs = {
        (role, topic)
        for topic, roles in expected_topics
        for role in roles
    }
    assert {
        (
            item["role"],
            item["message"]["topic"],
        )
        for item in refresh_messages
    } == expected_pairs
    assert all(
        set(item["message"]) == {"type", "topic"}
        and "text" not in item["message"]
        for item in refresh_messages
    )
    assert set(
        Notification.objects.values_list("event_type", flat=True)
    ) == {item.value for item in persistent_types}
    if domain_event == "housekeeping.task_changed":
        assert Notification.objects.count() == 0


@pytest.mark.django_db
def test_housekeeping_task_change_never_creates_notification(capture_role_sends):
    handle_domain_event(
        {
            "type": "housekeeping.task_changed",
            "payload": {
                "task_id": 41,
                "bed_code": "N-01",
                "reason": SENSITIVE_VALUES[4],
            },
        }
    )

    assert Notification.objects.count() == 0
    assert len(capture_role_sends) == 3
    assert all(
        item["message"] == {"type": "notifications.refresh", "topic": "tasks"}
        for item in capture_role_sends
    )
    assert SENSITIVE_VALUES[4] not in json.dumps(capture_role_sends)


@pytest.mark.django_db
def test_domain_notification_and_websocket_delivery_wait_for_commit_and_discard_rollback(
    django_capture_on_commit_callbacks,
    notification_user_factory,
    capture_role_sends,
):
    actor = notification_user_factory(UserRole.ADMINISTRADOR)

    with django_capture_on_commit_callbacks(execute=True):
        entry = register_entry(
            actor=actor,
            data={
                "full_name": "Paciente Ficticio Crítico Commit",
                "document_number": "TEST-CRITICAL-COMMIT",
                "age": 51,
                "reason": "Dato ficticio de commit.",
                "severity": Severity.CRITICO,
            },
        )
        assert Notification.objects.count() == 0
        assert capture_role_sends == []

    assert WaitlistEntry.objects.filter(pk=entry.pk).exists()
    assert Notification.objects.filter(
        event_type=NotificationEventType.CRITICAL_WAITLIST_ENTRY,
    ).count() == 2
    assert {
        item["role"]
        for item in capture_role_sends
        if item["message"]["type"] == "notifications.notification"
    } == {UserRole.ADMINISTRADOR, UserRole.MEDICO}


@pytest.mark.django_db(transaction=True)
def test_domain_rollback_discards_notifications_and_websocket_messages(
    django_capture_on_commit_callbacks,
    notification_user_factory,
    capture_role_sends,
):
    actor = notification_user_factory(UserRole.ADMINISTRADOR)

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        with pytest.raises(RuntimeError):
            with transaction.atomic():
                register_entry(
                    actor=actor,
                    data={
                        "full_name": "Paciente Ficticio Rollback",
                        "document_number": "TEST-CRITICAL-ROLLBACK",
                        "age": 51,
                        "reason": "Dato ficticio de rollback.",
                        "severity": Severity.CRITICO,
                    },
                )
                raise RuntimeError("Rollback esperado.")

    assert callbacks == []
    assert not WaitlistEntry.objects.filter(
        document_number="TEST-CRITICAL-ROLLBACK",
    ).exists()
    assert Notification.objects.count() == 0
    assert capture_role_sends == []


@pytest.mark.django_db(transaction=True)
def test_failed_core_handler_does_not_abort_clinical_order_and_logs_only_safe_fields(
    active_inpatient_factory,
    caplog,
    django_capture_on_commit_callbacks,
    monkeypatch,
):
    entry, _ = active_inpatient_factory(suffix="handler-failure")

    def failing_handler(event):
        raise RuntimeError(f"private event payload {event['payload']}")

    monkeypatch.setattr(core_events, "_event_handlers", [failing_handler])
    with caplog.at_level(logging.ERROR, logger="apps.core.events"):
        with django_capture_on_commit_callbacks(execute=True):
            order = create_medication_order(
                actor=entry.assigned_by,
                entry_id=entry.pk,
                drug="Fármaco ficticio",
                dose="10 mg",
                route=MedicationRoute.ORAL,
                frequency_hours=8,
                start_at=timezone.now(),
            )

    assert MedicationOrder.objects.filter(pk=order.pk).exists()
    failure_records = [
        record
        for record in caplog.records
        if record.name == "apps.core.events"
    ]
    assert len(failure_records) == 1
    failure = failure_records[0]
    assert failure.getMessage() == (
        "Event dispatch failure event=clinical.indication_created "
        "operation=handler error=RuntimeError"
    )
    assert failure.args == (
        "clinical.indication_created",
        "handler",
        "RuntimeError",
    )
    assert failure.exc_info is None
    assert not any(value in failure.getMessage() for value in SENSITIVE_VALUES)


@pytest.mark.django_db(transaction=True)
def test_notification_persistence_failure_does_not_abort_clinical_operation(
    active_inpatient_factory,
    caplog,
    django_capture_on_commit_callbacks,
    monkeypatch,
):
    entry, _ = active_inpatient_factory(suffix="persistence-failure")

    def fail_create(**kwargs):
        raise RuntimeError(SENSITIVE_VALUES[4])

    monkeypatch.setattr(Notification.objects, "create", fail_create)
    with caplog.at_level(logging.ERROR, logger="apps.notifications.events"):
        with django_capture_on_commit_callbacks(execute=True):
            order = create_medication_order(
                actor=entry.assigned_by,
                entry_id=entry.pk,
                drug="Fármaco ficticio",
                dose="10 mg",
                route=MedicationRoute.ORAL,
                frequency_hours=8,
                start_at=timezone.now(),
            )

    assert MedicationOrder.objects.filter(pk=order.pk).exists()
    assert Notification.objects.count() == 0
    failures = [
        record
        for record in caplog.records
        if record.name == "apps.notifications.events"
    ]
    assert len(failures) == 1
    failure = failures[0]
    assert failure.getMessage() == (
        "Notification failure event=clinical.indication_created "
        "operation=persistence error=RuntimeError"
    )
    assert failure.args == (
        "clinical.indication_created",
        "persistence",
        "RuntimeError",
    )
    assert failure.exc_info is None
    assert SENSITIVE_VALUES[4] not in failure.getMessage()
    assert SENSITIVE_VALUES[4] not in str(failure.args)


@pytest.mark.django_db(transaction=True)
def test_channel_layer_failure_does_not_abort_clinical_operation_or_log_payload(
    active_inpatient_factory,
    caplog,
    django_capture_on_commit_callbacks,
    monkeypatch,
):
    entry, _ = active_inpatient_factory(suffix="channel-failure")

    class BrokenChannelLayer:
        async def group_send(self, group, message):
            raise ConnectionError(SENSITIVE_VALUES[4])

    monkeypatch.setattr(
        "apps.notifications.events.get_channel_layer",
        lambda: BrokenChannelLayer(),
    )
    with caplog.at_level(logging.ERROR, logger="apps.notifications.events"):
        with django_capture_on_commit_callbacks(execute=True):
            order = create_medication_order(
                actor=entry.assigned_by,
                entry_id=entry.pk,
                drug="Fármaco ficticio",
                dose="10 mg",
                route=MedicationRoute.ORAL,
                frequency_hours=8,
                start_at=timezone.now(),
            )

    assert MedicationOrder.objects.filter(pk=order.pk).exists()
    assert Notification.objects.count() == 1
    failures = [
        record
        for record in caplog.records
        if record.name == "apps.notifications.events"
    ]
    assert len(failures) == 4
    assert all(
        failure.getMessage()
        == (
            "Notification failure event=clinical.indication_created "
            "operation=channel error=ConnectionError"
        )
        and failure.args
        == ("clinical.indication_created", "channel", "ConnectionError")
        and failure.exc_info is None
        for failure in failures
    )
    assert SENSITIVE_VALUES[4] not in caplog.text


@pytest.mark.django_db
def test_notification_producers_emit_safe_events_after_commit(
    active_inpatient_factory,
    django_capture_on_commit_callbacks,
    monkeypatch,
    notification_user_factory,
):
    entry, bed = active_inpatient_factory(suffix="producer-events")
    observed = []
    monkeypatch.setattr(core_events, "_dispatch_event", observed.append)

    with django_capture_on_commit_callbacks(execute=True):
        order = create_medication_order(
            actor=entry.assigned_by,
            entry_id=entry.pk,
            drug="SENSITIVE-INDICATION-f28a",
            dose="SENSITIVE-DOSE",
            route=MedicationRoute.ORAL,
            frequency_hours=8,
            start_at=timezone.now(),
        )
        assert observed == []

    assert observed == [
        {
            "type": "clinical.indication_created",
            "payload": {"bed_id": bed.pk, "bed_code": bed.code},
        },
    ]
    assert order.pk

    lab_user = notification_user_factory(
        UserRole.LABORATORIO,
        username="notifications-laboratory-producer",
    )
    observed.clear()
    with django_capture_on_commit_callbacks(execute=True):
        request = create_lab_request(
            actor=entry.assigned_by,
            entry_id=entry.pk,
            exam=LabExam.HEMOGRAMA,
            priority=LabPriority.URGENTE,
            notes=SENSITIVE_VALUES[4],
        )
        assert observed == []

    assert observed == [
        {
            "type": "lab.request_created",
            "payload": {
                "bed_id": bed.pk,
                "bed_code": bed.code,
                "priority": LabPriority.URGENTE,
            },
        },
    ]
    take_lab_sample(request_id=request.pk, actor=lab_user)
    observed.clear()
    with django_capture_on_commit_callbacks(execute=True):
        result_request = record_lab_result(
            request_id=request.pk,
            actor=lab_user,
            result_text=SENSITIVE_VALUES[3],
        )
        assert observed == []
    assert observed == [
        {
            "type": "lab.result_recorded",
            "payload": {"bed_id": bed.pk, "bed_code": bed.code},
        },
    ]
    assert result_request.pk

    observed.clear()
    with django_capture_on_commit_callbacks(execute=True):
        critical_entry = register_entry(
            actor=entry.assigned_by,
            data={
                "full_name": SENSITIVE_VALUES[0],
                "document_number": SENSITIVE_VALUES[1],
                "age": 57,
                "reason": SENSITIVE_VALUES[2],
                "severity": Severity.CRITICO,
            },
        )
        assert observed == []
    assert observed == [
        {
            "type": "waitlist.critical_registered",
            "payload": {},
        },
    ]
    assert critical_entry.pk
    serialized = json.dumps(observed, default=str)
    for sensitive_value in SENSITIVE_VALUES:
        assert sensitive_value not in serialized
    assert "SENSITIVE-DOSE" not in serialized


@pytest.mark.django_db(transaction=True)
def test_two_simultaneous_websocket_connections_cannot_consume_same_ticket(
    notification_user_factory,
):
    user = notification_user_factory(UserRole.MEDICO)
    ticket, _ = create_websocket_ticket(user=user)

    async def run():
        from config.asgi import application

        communicators = [
            WebsocketCommunicator(
                application,
                f"/ws/notifications/?ticket={ticket}",
                headers=[(b"origin", b"http://localhost:5173")],
            )
            for _ in range(2)
        ]
        results = await asyncio.gather(
            *(communicator.connect() for communicator in communicators)
        )
        assert [connected for connected, _ in results].count(True) == 1
        assert [connected for connected, _ in results].count(False) == 1
        for communicator, (connected, _) in zip(communicators, results):
            if connected:
                await communicator.disconnect()

    async_to_sync(run)()
    assert WebSocketTicket.objects.get().used_at is not None


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    ("origin", "should_connect"),
    (
        ("http://localhost:5173", True),
        ("https://localhost:5173", False),
        ("http://localhost", False),
        ("http://localhost:5174", False),
        ("http://localhost:5173.evil.test", False),
        ("http://127.0.0.1:5173", False),
    ),
)
def test_websocket_accepts_only_exact_scheme_host_and_port(
    notification_user_factory,
    origin,
    should_connect,
):
    user = notification_user_factory(UserRole.MEDICO)
    ticket, _ = create_websocket_ticket(user=user)

    async def run():
        from config.asgi import application

        communicator = WebsocketCommunicator(
            application,
            f"/ws/notifications/?ticket={ticket}",
            headers=[(b"origin", origin.encode("ascii"))],
        )
        connected, _ = await communicator.connect()
        assert connected is should_connect
        if connected:
            await communicator.disconnect()

    async_to_sync(run)()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(("inactive", "invalid_role"), ((True, False), (False, True)))
def test_websocket_rejects_inactive_user_and_user_with_invalid_role(
    notification_user_factory,
    inactive,
    invalid_role,
):
    user = notification_user_factory(UserRole.MEDICO)
    ticket, _ = create_websocket_ticket(user=user)
    if inactive:
        User.objects.filter(pk=user.pk).update(is_active=False)
    if invalid_role:
        User.objects.filter(pk=user.pk).update(role="unexpected-role")

    async def run():
        from config.asgi import application

        communicator = WebsocketCommunicator(
            application,
            f"/ws/notifications/?ticket={ticket}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        connected, _ = await communicator.connect()
        assert not connected

    async_to_sync(run)()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "query_string",
    ("", "?ticket=not-a-valid-ticket", f"?ticket={'a' * 43}"),
)
def test_websocket_rejects_missing_or_unknown_ticket(
    notification_user_factory,
    query_string,
):
    notification_user_factory(UserRole.MEDICO)

    async def run():
        from config.asgi import application

        communicator = WebsocketCommunicator(
            application,
            f"/ws/notifications/{query_string}",
            headers=[(b"origin", b"http://localhost:5173")],
        )
        connected, close_code = await communicator.connect()
        assert not connected
        assert close_code == 4401

    async_to_sync(run)()


@pytest.mark.django_db(transaction=True)
def test_websocket_revalidates_inactive_user_and_closes_connection(
    notification_user_factory,
    monkeypatch,
):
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
        from channels.db import database_sync_to_async

        await database_sync_to_async(
            lambda: User.objects.filter(pk=user.pk).update(is_active=False)
        )()
        output = await asyncio.wait_for(communicator.receive_output(), timeout=1)
        assert output == {"type": "websocket.close", "code": 4403}
        await communicator.disconnect()

    async_to_sync(run)()


@pytest.mark.django_db
def test_ticket_record_contains_only_hash_user_expiry_and_used_at(
    notification_user_factory,
):
    user = notification_user_factory(UserRole.ADMINISTRADOR)
    token, expires_at = create_websocket_ticket(user=user)
    ticket = WebSocketTicket.objects.get(user=user)

    assert set(ticket.__dict__) == {
        "_state",
        "id",
        "created_at",
        "updated_at",
        "token_hash",
        "user_id",
        "expires_at",
        "used_at",
    }
    assert ticket.token_hash == hashlib.sha256(token.encode("ascii")).hexdigest()
    assert len(ticket.token_hash) == 64
    assert token not in ticket.token_hash
    assert timedelta(seconds=29) <= expires_at - timezone.now() <= timedelta(seconds=30)


@pytest.mark.django_db
def test_notification_api_methods_require_auth_and_reject_non_post_mutations(
    notification_user_factory,
):
    user = notification_user_factory(UserRole.MEDICO)
    client = APIClient()
    client.force_authenticate(user=user)
    method_only_paths = (
        "/api/notifications/",
        "/api/notifications/ws-ticket/",
        "/api/notifications/read-all/",
        "/api/notifications/123/read/",
    )

    for path in method_only_paths:
        assert client.put(path, {}, format="json").status_code == 405
        assert client.patch(path, {}, format="json").status_code == 405
        assert client.delete(path).status_code == 405

    client.force_authenticate(user=None)
    for path in (
        "/api/notifications/",
        "/api/notifications/ws-ticket/",
        "/api/notifications/read-all/",
        "/api/notifications/123/read/",
    ):
        assert client.get(path).status_code == 401
        assert client.post(path, {}, format="json").status_code == 401


@pytest.mark.django_db
def test_database_enforces_unique_user_notification_read(
    notification_user_factory,
):
    user = notification_user_factory(UserRole.MEDICO)
    notification = Notification.objects.create(
        event_type=NotificationEventType.CRITICAL_WAITLIST_ENTRY,
        recipient_role=UserRole.MEDICO,
        message="Nuevo paciente crítico en lista de espera",
    )
    NotificationRead.objects.create(user=user, notification=notification)

    with pytest.raises(IntegrityError), transaction.atomic():
        NotificationRead.objects.bulk_create(
            [NotificationRead(user=user, notification=notification)]
        )


@pytest.mark.django_db
def test_purge_notifications_retains_recent_rows_and_is_idempotent(
    notification_user_factory,
    capsys,
):
    user = notification_user_factory(UserRole.MEDICO)
    old_notification = Notification.objects.create(
        event_type=NotificationEventType.CRITICAL_WAITLIST_ENTRY,
        recipient_role=UserRole.MEDICO,
        message="Nuevo paciente crítico en lista de espera",
    )
    recent_notification = Notification.objects.create(
        event_type=NotificationEventType.CRITICAL_WAITLIST_ENTRY,
        recipient_role=UserRole.MEDICO,
        message="Nuevo paciente crítico en lista de espera",
    )
    now = timezone.now()
    Notification.objects.filter(pk=old_notification.pk).update(
        created_at=now - timedelta(days=31)
    )
    Notification.objects.filter(pk=recent_notification.pk).update(
        created_at=now - timedelta(days=29)
    )
    ticket, _ = create_websocket_ticket(user=user)
    recent_expired_ticket, _ = create_websocket_ticket(
        user=notification_user_factory(
            UserRole.ENFERMERIA,
            username="purge-recent-expired-ticket",
        ),
    )
    WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(ticket.encode("ascii")).hexdigest()
    ).update(expires_at=now - timedelta(days=1, seconds=1))
    WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(recent_expired_ticket.encode("ascii")).hexdigest()
    ).update(expires_at=now - timedelta(hours=1))

    call_command("purge_notifications")
    first_output = capsys.readouterr().out
    call_command("purge_notifications")
    second_output = capsys.readouterr().out

    assert not Notification.objects.filter(pk=old_notification.pk).exists()
    assert Notification.objects.filter(pk=recent_notification.pk).exists()
    assert not WebSocketTicket.objects.filter(user=user).exists()
    assert WebSocketTicket.objects.filter(
        token_hash=hashlib.sha256(recent_expired_ticket.encode("ascii")).hexdigest()
    ).exists()
    assert "Notificaciones eliminadas: 1" in first_output
    assert "Notificaciones eliminadas: 0" in second_output


@pytest.mark.django_db
def test_apps_that_emit_events_do_not_import_notifications():
    backend_root = Path(__file__).resolve().parents[3]
    for app_name in ("clinical", "lab", "waitlist"):
        sources = (backend_root / "apps" / app_name).rglob("*.py")
        for source in sources:
            tree = ast.parse(source.read_text(encoding="utf-8"))
            imported_modules = []
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    imported_modules.append(node.module)
                elif isinstance(node, ast.Import):
                    imported_modules.extend(alias.name for alias in node.names)
            assert not any(
                module == "apps.notifications"
                or module.startswith("apps.notifications.")
                for module in imported_modules
            ), source


@pytest.mark.django_db
def test_app_ready_registers_notification_handler():
    from apps.core.events import _event_handlers
    from apps.notifications.events import handle_domain_event as registered_handler

    assert _event_handlers.count(registered_handler) == 1


@pytest.mark.django_db
def test_test_settings_only_override_the_channel_layer():
    from config import settings, settings_test

    assert settings_test.CHANNEL_LAYERS == {
        "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"},
    }
    for setting_name in vars(settings):
        if setting_name.isupper() and setting_name != "CHANNEL_LAYERS":
            assert getattr(settings_test, setting_name) == getattr(
                settings,
                setting_name,
            )


@pytest.mark.django_db(transaction=True)
def test_role_group_delivery_matrix_isolated_for_all_six_roles(
    notification_user_factory,
):
    role_users = {
        role: notification_user_factory(role, username=f"role-matrix-{role}")
        for role in UserRole.values
    }
    tickets = {
        role: create_websocket_ticket(user=user)[0]
        for role, user in role_users.items()
    }

    async def run():
        from config.asgi import application

        communicators = {}
        for role, ticket in tickets.items():
            communicator = WebsocketCommunicator(
                application,
                f"/ws/notifications/?ticket={ticket}",
                headers=[(b"origin", b"http://localhost:5173")],
            )
            connected, _ = await communicator.connect()
            assert connected
            communicators[role] = communicator

        for target_role in UserRole.values:
            await get_channel_layer().group_send(
                role_group_name(target_role),
                {"type": "notifications.refresh", "topic": "beds"},
            )
            for recipient_role, communicator in communicators.items():
                if recipient_role == target_role:
                    assert await communicator.receive_json_from() == {
                        "type": "refresh",
                        "topic": "beds",
                    }
                else:
                    assert await communicator.receive_nothing(timeout=0.005)

        for communicator in communicators.values():
            await communicator.disconnect()

    async_to_sync(run)()


@pytest.mark.django_db
def test_notification_api_does_not_expose_read_or_ticket_mutations_via_get(
    notification_user_factory,
):
    user = notification_user_factory(UserRole.MEDICO)
    client = APIClient()
    client.force_authenticate(user=user)

    assert client.get("/api/notifications/read-all/").status_code == 405
    assert client.get("/api/notifications/ws-ticket/").status_code == 405
    assert client.get("/api/notifications/404/read/").status_code == 405


