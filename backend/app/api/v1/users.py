"""Authenticated user profile (`UserInfo`) endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.api.deps import AppContainer, CurrentActor, get_client_ip, get_container, require_authenticated
from app.schemas.user import UserProfileResponse, UserProfileUpdateRequest

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserProfileResponse)
async def get_my_profile(
    actor: CurrentActor = Depends(require_authenticated),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Fetch current authenticated user's profile."""
    return await container.auth.get_user_profile(actor.user_id)


@router.patch("/me", response_model=UserProfileResponse)
async def update_my_profile(
    payload: UserProfileUpdateRequest,
    actor: CurrentActor = Depends(require_authenticated),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Update editable citizen profile details (OTP required for phone change)."""
    return await container.auth.update_user_profile(actor.user_id, payload, ip_address=ip)
