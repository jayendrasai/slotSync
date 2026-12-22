"""Citizen booking lifecycle REST endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status

from app.api.deps import AppContainer, CurrentActor, get_client_ip, get_container, require_citizen
from app.schemas.booking import BookingResponse, CreateBookingRequest, RescheduleBookingRequest

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingResponse, status_code=status.HTTP_201_CREATED)
async def create_booking(
    payload: CreateBookingRequest,
    actor: CurrentActor = Depends(require_citizen),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Enter priority lock, verify capacity, generate unique token, and lock queue position."""
    return await container.bookings.create_booking(
        citizen_id=actor.user_id,
        payload=payload,
        ip_address=ip,
    )


@router.get("/my", response_model=list[BookingResponse])
async def list_my_bookings(
    actor: CurrentActor = Depends(require_citizen),
    container: AppContainer = Depends(get_container),
) -> list[dict[str, Any]]:
    """Return active and historical bookings for the signed-in citizen."""
    return await container.bookings.list_my_bookings(actor.user_id)


@router.get("/{booking_id}", response_model=BookingResponse)
async def get_booking(
    booking_id: str,
    actor: CurrentActor = Depends(require_citizen),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Fetch a single booking owned by the signed-in citizen."""
    return await container.bookings.get_booking_for_citizen(actor.user_id, booking_id)


@router.get("/{booking_id}/suggestions")
async def get_booking_suggestions(
    booking_id: str,
    actor: CurrentActor = Depends(require_citizen),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Compute the optimal alternative slot for a booking via the adaptive scheduler."""
    return await container.bookings.get_suggestions_for_booking(actor.user_id, booking_id)


@router.patch("/{booking_id}/reschedule", response_model=BookingResponse)
async def reschedule_booking(
    booking_id: str,
    payload: RescheduleBookingRequest,
    actor: CurrentActor = Depends(require_citizen),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Move a booking to the suggested slot (1-tap) or a user-selected slot."""
    return await container.bookings.reschedule_booking(
        citizen_id=actor.user_id,
        booking_id=booking_id,
        payload=payload,
        ip_address=ip,
    )


@router.delete("/{booking_id}", response_model=BookingResponse)
async def cancel_booking(
    booking_id: str,
    actor: CurrentActor = Depends(require_citizen),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Cancel a booking, release its seat, and broadcast queue shift."""
    return await container.bookings.cancel_booking(
        citizen_id=actor.user_id,
        booking_id=booking_id,
        ip_address=ip,
    )
