"""Real-time notification fan-out combining WebSockets and simulated SMS logs."""

from __future__ import annotations

from typing import Any

from app.core.logging import get_logger
from app.ws.manager import ConnectionManager, slot_channel_key

logger = get_logger("slotsync.notifications")


class NotificationService:
    """Delivers real-time WebSocket updates and simulated SMS messages."""

    def __init__(self, ws_manager: ConnectionManager) -> None:
        self._ws = ws_manager

    async def notify_booking_confirmed(self, user_id: str, booking: dict[str, Any]) -> None:
        await self._ws.send_user(user_id, "BOOKING_CONFIRMED", booking)
        logger.info(
            "sms_simulated",
            extra={
                "kind": "BOOKING_CONFIRMED",
                "phone": booking.get("applicantPhone"),
                "token": booking.get("tokenNumber"),
                "slot": f"{booking.get('appointmentDate')} {booking.get('slotPeriod')}",
            },
        )

    async def notify_your_turn(self, user_id: str, booking: dict[str, Any], counter_number: int | None) -> None:
        payload = {
            "bookingId": booking.get("id"),
            "tokenNumber": booking.get("tokenNumber"),
            "serviceName": booking.get("serviceName"),
            "counterNumber": counter_number,
            "message": f"Token {booking.get('tokenNumber')} — please proceed to Counter {counter_number or 1}.",
        }
        await self._ws.send_user(user_id, "YOUR_TURN", payload)
        logger.info(
            "sms_simulated",
            extra={
                "kind": "YOUR_TURN",
                "phone": booking.get("applicantPhone"),
                "bookingId": payload["bookingId"],
                "tokenNumber": payload["tokenNumber"],
                "serviceName": payload["serviceName"],
                "counterNumber": payload["counterNumber"],
                "smsText": payload["message"],
            },
        )

    async def notify_officer_absent_reschedule(self, user_id: str, booking: dict[str, Any]) -> None:
        payload = {
            "bookingId": booking.get("id"),
            "tokenNumber": booking.get("tokenNumber"),
            "serviceName": booking.get("serviceName"),
            "originalDate": booking.get("appointmentDate"),
            "originalSlotPeriod": booking.get("slotPeriod"),
            "suggestedSlot": booking.get("suggestedSlot"),
            "reason": booking.get("rescheduleReason"),
        }
        await self._ws.send_user(user_id, "OFFICER_ABSENT_RESCHEDULE", payload)
        logger.info(
            "sms_simulated",
            extra={
                "kind": "OFFICER_ABSENT_RESCHEDULE",
                "phone": booking.get("applicantPhone"),
                "token": booking.get("tokenNumber"),
                "suggested": booking.get("suggestedSlot"),
            },
        )

    async def broadcast_queue_shifted(
        self,
        *,
        location_id: str,
        service_id: str,
        date: str,
        slot_period: str,
        queue_snapshot: list[dict[str, Any]],
        reason: str,
    ) -> None:
        channel = slot_channel_key(location_id, service_id, date, slot_period)
        await self._ws.broadcast_slot(
            channel,
            "QUEUE_SHIFTED",
            {
                "locationId": location_id,
                "serviceId": service_id,
                "date": date,
                "slotPeriod": slot_period,
                "reason": reason,
                "queue": queue_snapshot,
            },
        )

    async def broadcast_token_called(
        self,
        *,
        location_id: str,
        service_id: str,
        date: str,
        slot_period: str,
        booking: dict[str, Any],
        counter_number: int | None,
    ) -> None:
        channel = slot_channel_key(location_id, service_id, date, slot_period)
        await self._ws.broadcast_slot(
            channel,
            "TOKEN_CALLED",
            {
                "locationId": location_id,
                "serviceId": service_id,
                "date": date,
                "slotPeriod": slot_period,
                "bookingId": booking.get("id"),
                "tokenNumber": booking.get("tokenNumber"),
                "counterNumber": counter_number,
            },
        )

    async def broadcast_slot_capacity_changed(
        self,
        *,
        location_id: str,
        service_id: str,
        date: str,
        slot_period: str,
        active_officers_count: int,
        max_capacity: int,
        booked_count: int,
    ) -> None:
        channel = slot_channel_key(location_id, service_id, date, slot_period)
        await self._ws.broadcast_slot(
            channel,
            "SLOT_CAPACITY_CHANGED",
            {
                "locationId": location_id,
                "serviceId": service_id,
                "date": date,
                "slotPeriod": slot_period,
                "activeOfficersCount": active_officers_count,
                "maxCapacity": max_capacity,
                "bookedCount": booked_count,
                "seatsLeft": max(0, max_capacity - booked_count),
            },
        )
