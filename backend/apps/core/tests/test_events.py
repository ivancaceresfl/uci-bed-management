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
