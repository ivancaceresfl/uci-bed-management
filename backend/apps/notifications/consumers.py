import asyncio
import hashlib
import logging
import re
import time
from collections import defaultdict
from threading import Lock
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.utils import timezone

from apps.accounts.choices import UserRole
from apps.accounts.models import User
from apps.notifications.events import role_group_name
from apps.notifications.models import WebSocketTicket


logger = logging.getLogger(__name__)
MAX_CONNECTIONS_PER_USER = 3
MAX_CONNECTION_AGE_SECONDS = 30 * 60
ROLE_REVALIDATION_INTERVAL_SECONDS = 5 * 60
TICKET_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}\Z")


class ConnectionRegistry:
    def __init__(self):
        self._connections = defaultdict(list)
        self._lock = Lock()

    def register(self, user_id, channel_name):
        with self._lock:
            connections = self._connections[user_id]
            connections.append((time.monotonic(), channel_name))
            if len(connections) > MAX_CONNECTIONS_PER_USER:
                return connections.pop(0)
            return None

    def restore(self, user_id, connection):
        with self._lock:
            connections = self._connections[user_id]
            connections.append(connection)
            connections.sort(key=lambda item: item[0])

    def discard(self, user_id, channel_name):
        with self._lock:
            connections = self._connections.get(user_id, [])
            remaining = [
                (opened_at, name)
                for opened_at, name in connections
                if name != channel_name
            ]
            if remaining:
                self._connections[user_id] = remaining
            else:
                self._connections.pop(user_id, None)


connection_registry = ConnectionRegistry()


@database_sync_to_async
def _consume_ticket(raw_ticket):
    if not isinstance(raw_ticket, str) or not TICKET_PATTERN.fullmatch(raw_ticket):
        return None
    ticket_bytes = raw_ticket.encode("ascii")
    ticket_hash = hashlib.sha256(ticket_bytes).hexdigest()
    now = timezone.now()
    user_id = (
        WebSocketTicket.objects.filter(
            token_hash=ticket_hash,
            used_at__isnull=True,
            expires_at__gt=now,
        )
        .values_list("user_id", flat=True)
        .first()
    )
    if user_id is None:
        return None
    updated = WebSocketTicket.objects.filter(
        token_hash=ticket_hash,
        used_at__isnull=True,
        expires_at__gt=now,
    ).update(used_at=now)
    if updated != 1:
        return None
    user = User.objects.filter(pk=user_id, is_active=True).values("role").first()
    if user is None or user["role"] not in UserRole.values:
        return None
    return user_id, user["role"]


@database_sync_to_async
def _user_still_authorized(user_id, role):
    return User.objects.filter(
        pk=user_id,
        is_active=True,
        role=role,
    ).exists()


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        ticket = self._ticket_from_query_string()
        try:
            identity = await _consume_ticket(ticket)
        except Exception as error:
            logger.error("WebSocket ticket validation failed: %s", type(error).__name__)
            await self.close(code=1013)
            return
        if identity is None:
            await self.close(code=4401)
            return

        self.user_id, self.role = identity
        self.group_name = role_group_name(self.role)
        self.connection_started = time.monotonic()
        try:
            await self.channel_layer.group_add(self.group_name, self.channel_name)
        except Exception as error:
            logger.error("WebSocket channel setup failed: %s", type(error).__name__)
            await self.close(code=1013)
            return

        previous_connection = connection_registry.register(
            self.user_id,
            self.channel_name,
        )
        if previous_connection is not None:
            try:
                await self.channel_layer.send(
                    previous_connection[1],
                    {"type": "notifications.connection_replaced"},
                )
            except Exception as error:
                connection_registry.discard(self.user_id, self.channel_name)
                connection_registry.restore(self.user_id, previous_connection)
                await self.channel_layer.group_discard(
                    self.group_name,
                    self.channel_name,
                )
                logger.error(
                    "WebSocket connection replacement failed: %s",
                    type(error).__name__,
                )
                await self.close(code=1013)
                return

        await self.accept()
        self.monitor_task = asyncio.create_task(self._monitor_connection())

    async def disconnect(self, close_code):
        monitor_task = getattr(self, "monitor_task", None)
        if monitor_task is not None:
            monitor_task.cancel()
        if hasattr(self, "user_id"):
            connection_registry.discard(self.user_id, self.channel_name)
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name,
            )

    async def receive_json(self, content, **kwargs):
        await self.close(code=1008)

    async def notifications_notification(self, event):
        await self.send_json(
            {
                "type": "notification",
                "notification": event["notification"],
            }
        )

    async def notifications_refresh(self, event):
        await self.send_json(
            {
                "type": "refresh",
                "topic": event["topic"],
            }
        )

    async def notifications_connection_replaced(self, event):
        await self.close(code=4008)

    async def _monitor_connection(self):
        next_validation = ROLE_REVALIDATION_INTERVAL_SECONDS
        while True:
            elapsed = time.monotonic() - self.connection_started
            remaining = MAX_CONNECTION_AGE_SECONDS - elapsed
            if remaining <= 0:
                await self.close(code=4408)
                return

            wait_time = min(next_validation, remaining)
            await asyncio.sleep(wait_time)
            elapsed = time.monotonic() - self.connection_started
            if elapsed >= MAX_CONNECTION_AGE_SECONDS:
                await self.close(code=4408)
                return
            if wait_time == next_validation:
                try:
                    authorized = await _user_still_authorized(
                        self.user_id,
                        self.role,
                    )
                except Exception as error:
                    logger.error(
                        "WebSocket role revalidation failed: %s",
                        type(error).__name__,
                    )
                    await self.close(code=1013)
                    return
                if not authorized:
                    await self.close(code=4403)
                    return

    def _ticket_from_query_string(self):
        try:
            query_string = self.scope.get("query_string", b"").decode("ascii")
        except UnicodeDecodeError:
            return None
        query = parse_qs(query_string, keep_blank_values=True)
        tickets = query.get("ticket", ())
        if len(tickets) != 1:
            return None
        return tickets[0]
