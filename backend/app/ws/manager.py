"""Async WebSocket connection manager for pooled slot channels and user channels."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

from app.core.logging import get_logger
from app.core.metrics import metrics

logger = get_logger("slotsync.ws")


def slot_channel_key(location_id: str, service_id: str, date: str, slot_period: str) -> str:
    """Canonical channel identifier for a pooled service slot window."""
    return f"{location_id}:{service_id}:{date}:{slot_period}"


class ConnectionManager:
    """Tracks live WebSocket connections and fans out real-time JSON events safely."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._slot_channels: dict[str, set[WebSocket]] = defaultdict(set)
        self._user_channels: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect_slot(self, channel: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._slot_channels[channel].add(websocket)
            self._update_gauge()
        logger.info("ws_slot_connected", extra={"channel": channel})

    async def disconnect_slot(self, channel: str, websocket: WebSocket) -> None:
        async with self._lock:
            sockets = self._slot_channels.get(channel)
            if sockets and websocket in sockets:
                sockets.remove(websocket)
                if not sockets:
                    del self._slot_channels[channel]
            self._update_gauge()

    async def connect_user(self, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._user_channels[user_id].add(websocket)
            self._update_gauge()
        logger.info("ws_user_connected", extra={"user_id": user_id})

    async def disconnect_user(self, user_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            sockets = self._user_channels.get(user_id)
            if sockets and websocket in sockets:
                sockets.remove(websocket)
                if not sockets:
                    del self._user_channels[user_id]
            self._update_gauge()

    async def broadcast_slot(self, channel: str, event: str, payload: dict[str, Any]) -> None:
        """Broadcast an event to all subscribers in a slot channel; drops dead sockets."""
        async with self._lock:
            targets = list(self._slot_channels.get(channel, ()))
        await self._send_many(targets, event, payload, kind="slot", key=channel)

    async def send_user(self, user_id: str, event: str, payload: dict[str, Any]) -> None:
        """Push an instant event to all active tabs/devices belonging to a single citizen."""
        async with self._lock:
            targets = list(self._user_channels.get(user_id, ()))
        await self._send_many(targets, event, payload, kind="user", key=user_id)

    async def _send_many(
        self,
        targets: list[WebSocket],
        event: str,
        payload: dict[str, Any],
        *,
        kind: str,
        key: str,
    ) -> None:
        if not targets:
            return
        message = {"event": event, "payload": payload}
        stale: list[WebSocket] = []
        for socket in targets:
            try:
                await socket.send_json(message)
                metrics.inc("ws_messages_sent_total")
            except Exception:
                stale.append(socket)
        if stale:
            async with self._lock:
                bucket = self._slot_channels if kind == "slot" else self._user_channels
                active = bucket.get(key)
                if active:
                    for sock in stale:
                        active.discard(sock)
                    if not active:
                        del bucket[key]
                self._update_gauge()

    def _update_gauge(self) -> None:
        total_slot = sum(len(s) for s in self._slot_channels.values())
        total_user = sum(len(s) for s in self._user_channels.values())
        metrics.set_gauge("ws_active_connections", total_slot + total_user)
