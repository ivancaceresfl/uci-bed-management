import logging

from django.db import transaction


logger = logging.getLogger(__name__)
_event_handlers = []


def register_event_handler(handler):
    if not callable(handler):
        raise TypeError("El manejador de eventos debe ser invocable.")
    if handler not in _event_handlers:
        _event_handlers.append(handler)


def _dispatch_event(event):
    for handler in tuple(_event_handlers):
        try:
            handler(event)
        except Exception as error:
            logger.error(
                "Event dispatch failure event=%s operation=%s error=%s",
                event["type"],
                "handler",
                type(error).__name__,
            )


def emit_event(event_type, payload):
    event = {"type": event_type, "payload": dict(payload)}
    transaction.on_commit(lambda: _dispatch_event(event), robust=True)
