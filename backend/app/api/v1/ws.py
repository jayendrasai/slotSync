"""Real-time WebSocket endpoints for pooled slot queues and individual citizen notifications."""

from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.api.deps import AppContainer
from app.core.constants import UserRole
from app.core.exceptions import AuthenticationError
from app.core.security import decode_access_token
from app.ws.manager import slot_channel_key

router = APIRouter(tags=["websockets"])


def _verify_ws_token(websocket: WebSocket, container: AppContainer) -> dict | None:
    token = websocket.query_params.get("token")
    if not token:
        if container.settings.require_ws_auth:
            return None
        return {}
    try:
        return decode_access_token(token, container.settings)
    except AuthenticationError:
        return None


@router.websocket("/ws/queue/{location_id}/{service_id}/{date}/{slot_period}")
async def ws_slot_queue(
    websocket: WebSocket,
    location_id: str,
    service_id: str,
    date: str,
    slot_period: str,
) -> None:
    """Subscribe to live queue shifts, token calls, and capacity changes for a pooled slot."""
    container: AppContainer = websocket.app.state.container
    if container.settings.require_ws_auth:
        claims = _verify_ws_token(websocket, container)
        if claims is None:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

    channel = slot_channel_key(location_id, service_id, date, slot_period)
    await container.ws_manager.connect_slot(channel, websocket)
    try:
        await websocket.send_json({"event": "CONNECTED", "payload": {"channel": channel}})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event": "PONG", "payload": {}})
    except WebSocketDisconnect:
        await container.ws_manager.disconnect_slot(channel, websocket)
    except Exception:
        await container.ws_manager.disconnect_slot(channel, websocket)


@router.websocket("/ws/user/{user_id}")
async def ws_user_channel(websocket: WebSocket, user_id: str) -> None:
    """Subscribe to personal notifications (`YOUR_TURN`, `OFFICER_ABSENT_RESCHEDULE`, `BOOKING_CONFIRMED`)."""
    container: AppContainer = websocket.app.state.container
    claims = _verify_ws_token(websocket, container)
    if container.settings.require_ws_auth:
        if claims is None:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        if str(claims.get("sub")) != user_id and claims.get("role") != UserRole.ADMIN.value:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

    await container.ws_manager.connect_user(user_id, websocket)
    try:
        await websocket.send_json({"event": "CONNECTED", "payload": {"userId": user_id}})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event": "PONG", "payload": {}})
    except WebSocketDisconnect:
        await container.ws_manager.disconnect_user(user_id, websocket)
    except Exception:
        await container.ws_manager.disconnect_user(user_id, websocket)
