"""Authentication and OTP REST endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status

from app.api.deps import AppContainer, get_client_ip, get_container
from app.core.exceptions import AuthorizationError
from app.schemas.auth import (
    AdminLoginRequest,
    AuthTokenResponse,
    CitizenLoginRequest,
    CitizenRegisterRequest,
    OfficerLoginRequest,
    OfficerRegisterRequest,
    OtpSendRequest,
    OtpSendResponse,
    OtpVerifyRequest,
    OtpVerifyResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/otp/send", response_model=OtpSendResponse)
async def send_otp(
    payload: OtpSendRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Send a simulated 6-digit SMS OTP valid for 5 minutes."""
    return await container.otp.send_otp(payload.phone, payload.purpose)


@router.post("/otp/verify", response_model=OtpVerifyResponse)
async def verify_otp(
    payload: OtpVerifyRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Verify a 6-digit OTP and issue a short-lived verification token."""
    return await container.otp.verify_otp(payload.phone, payload.otp, payload.purpose)


@router.post("/citizen/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def register_citizen(
    payload: CitizenRegisterRequest,
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Register a citizen after OTP verification and issue a JWT."""
    return await container.auth.register_citizen(payload, ip_address=ip)


@router.post("/citizen/login", response_model=AuthTokenResponse)
async def login_citizen(
    payload: CitizenLoginRequest,
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Authenticate a citizen via phone number and password."""
    return await container.auth.login_citizen(payload, ip_address=ip)


@router.post("/officer/register", status_code=status.HTTP_201_CREATED)
async def register_officer(
    payload: OfficerRegisterRequest,
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Register a government officer (`isApproved: false` until Admin approves)."""
    officer = await container.auth.register_officer(payload, ip_address=ip)
    return {
        "message": "Registration submitted successfully. Please wait for Admin approval before logging in.",
        "officer": officer,
    }


@router.post("/officer/login", response_model=AuthTokenResponse)
async def login_officer(
    payload: OfficerLoginRequest,
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Authenticate an approved officer via `employeeId` and password."""
    return await container.auth.login_officer(payload, ip_address=ip)


@router.post("/admin/login", response_model=AuthTokenResponse)
async def login_admin(
    payload: AdminLoginRequest,
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Authenticate an administrator via email/phone and password."""
    return await container.auth.login_admin(payload, ip_address=ip)


@router.get("/demo-accounts")
async def list_demo_accounts(
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Return seeded prototype demo account hints strictly when ENABLE_DEMO_MODE=true."""
    if not container.settings.enable_demo_mode:
        raise AuthorizationError("Demo accounts endpoint is disabled in this environment.")
    return {
        "enabled": True,
        "accounts": [
            {"label": "Citizen (Standard)", "role": "citizen", "identifier": "9876543210", "password": "Password@123", "hint": "Ravi Kumar · Age 28"},
            {"label": "Citizen (Senior 60+)", "role": "citizen", "identifier": "9876543211", "password": "Password@123", "hint": "Lakshmi Devi · Age 68 · Tier 2"},
            {"label": "Citizen (Diff. Abled)", "role": "citizen", "identifier": "9876543212", "password": "Password@123", "hint": "Suresh Babu · Tier 1"},
            {"label": "Officer 1 (RTO Counter 1)", "role": "officer", "identifier": "EMP_RTO_101", "password": "Password@123", "hint": "Kakinada RTO · Approved"},
            {"label": "Officer 2 (RTO Counter 2)", "role": "officer", "identifier": "EMP_RTO_102", "password": "Password@123", "hint": "Mark Absent to test rescheduling"},
            {"label": "Admin", "role": "admin", "identifier": "admin@slotsync.gov.in", "password": "Password@123", "hint": "Approvals, KPIs & ML Lab"},
        ],
    }
