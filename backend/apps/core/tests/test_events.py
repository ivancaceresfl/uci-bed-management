import logging

import pytest
from django.db import transaction

from apps.core import events


@pytest.mark.django_db
def test_emit_event_dispatches_only_after_commit(
    django_capture_on_commit_callbacks,
    monkeypatch,
):
    dispatched = []
    monkeypatch.setattr(events, "_dispatch_event", dispatched.append)

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        events.emit_event(
            "test.event",
            {"record_id": 17},
        )
        assert dispatched == []

    assert len(callbacks) == 1
    assert dispatched == [
        {"type": "test.event", "payload": {"record_id": 17}}
    ]


@pytest.mark.django_db(transaction=True)
def test_emit_event_callback_is_discarded_on_rollback(
    django_capture_on_commit_callbacks,
    monkeypatch,
):
    dispatched = []
    monkeypatch.setattr(events, "_dispatch_event", dispatched.append)

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        with pytest.raises(RuntimeError):
            with transaction.atomic():
                events.emit_event(
                    "test.event",
                    {"record_id": 17},
                )
                raise RuntimeError("Rollback esperado.")

    assert callbacks == []
    assert dispatched == []


@pytest.mark.django_db
def test_handler_failure_is_logged_without_stopping_dispatch(
    caplog,
    django_capture_on_commit_callbacks,
    monkeypatch,
):
    monkeypatch.setattr(events, "_event_handlers", [])
    observed = []

    def failing_handler(event):
        raise ValueError(f"private payload: {event['payload']['record_id']}")

    events.register_event_handler(failing_handler)
    events.register_event_handler(observed.append)

    with caplog.at_level(logging.ERROR, logger="apps.core.events"):
        with django_capture_on_commit_callbacks(execute=True):
            events.emit_event("patient.updated", {"record_id": "sensitive-id"})

    assert len(observed) == 1
    failure_records = [
        record
        for record in caplog.records
        if record.name == "apps.core.events"
    ]
    assert len(failure_records) == 1
    failure = failure_records[0]
    assert failure.getMessage() == (
        "Event dispatch failure event=patient.updated "
        "operation=handler error=ValueError"
    )
    assert failure.args == ("patient.updated", "handler", "ValueError")
    assert failure.exc_info is None
    assert "sensitive-id" not in caplog.text
    assert "private payload" not in caplog.text
