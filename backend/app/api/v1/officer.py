"""Officer attendance and pooled counter queue endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import AppContainer, CurrentActor, get_client_ip, get_container, require_officer
from app.schemas.booking import BookingResponse
from app.schemas.officer import AttendanceRequest, AttendanceResponse, CallNextRequest, NoShowRequest

router = APIRouter(prefix="/officer", tags=["officer"])


@router.get("/me")
async def get_officer_profile(
    actor: CurrentActor = Depends(require_officer),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Fetch officer profile, assigned services, and daily attendance status."""
    return await container.officers.get_profile(actor.user_id)


@router.post("/attendance", response_model=AttendanceResponse)
async def submit_attendance(
    payload: AttendanceRequest,
    actor: CurrentActor = Depends(require_officer),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Mark daily status (`available`, `absent`, `on_break`); triggers adaptive rescheduling if `absent`."""
    return await container.officers.submit_attendance(
        officer_id=actor.user_id,
        payload=payload,
        ip_address=ip,
    )


@router.get("/queue")
async def get_officer_queue(
    serviceId: str | None = Query(default=None),
    appointmentDate: str | None = Query(default=None),
    slotPeriod: str | None = Query(default=None),
    actor: CurrentActor = Depends(require_officer),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Return sorted live queue across the officer's pooled services."""
    return await container.officers.get_queue(
        officer_id=actor.user_id,
        service_id=serviceId,
        appointment_date=appointmentDate,
        slot_period=slotPeriod,
    )


@router.post("/queue/call-next", response_model=BookingResponse)
async def call_next_token(
    payload: CallNextRequest,
    actor: CurrentActor = Depends(require_officer),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Atomically claim the top waiting token in the officer's service pool."""
    return await container.officers.call_next(
        officer_id=actor.user_id,
        payload=payload,
        ip_address=ip,
    )


@router.patch("/bookings/{booking_id}/complete", response_model=BookingResponse)
async def complete_booking(
    booking_id: str,
    actor: CurrentActor = Depends(require_officer),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Mark token completed, update rolling processing duration, and broadcast queue shift."""
    return await container.officers.complete_booking(
        officer_id=actor.user_id,
        booking_id=booking_id,
        ip_address=ip,
    )


@router.patch("/bookings/{booking_id}/no-show", response_model=BookingResponse)
async def mark_no_show(
    booking_id: str,
    payload: NoShowRequest = NoShowRequest(),
    actor: CurrentActor = Depends(require_officer),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Mark token no-show after 5-minute grace period (or explicit dev override) and shift queue."""
    return await container.officers.mark_no_show(
        officer_id=actor.user_id,
        booking_id=booking_id,
        payload=payload,
        ip_address=ip,
    )
