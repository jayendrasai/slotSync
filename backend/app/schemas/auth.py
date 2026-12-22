"""Authentication and OTP request/response schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field


class OtpSendRequest(BaseModel):
    """Request to send a 6-digit simulated SMS OTP."""

    phone: str = Field(..., min_length=10, max_length=16)
    purpose: Literal["citizen_register", "officer_register", "phone_change"] = "citizen_register"


class OtpSendResponse(BaseModel):
    """OTP send response (includes `devOtp` strictly when debug mode is enabled)."""

    message: str
    phone: str
    expiresInSeconds: int
    devOtp: str | None = None


class OtpVerifyRequest(BaseModel):
    """Request to verify a previously issued 6-digit OTP."""

    phone: str = Field(..., min_length=10, max_length=16)
    otp: str = Field(..., pattern=r"^\d{6}$")
    purpose: Literal["citizen_register", "officer_register", "phone_change"] = "citizen_register"


class OtpVerifyResponse(BaseModel):
    """OTP verification result."""

    verified: bool
    phone: str
    verificationToken: str


class CitizenRegisterRequest(BaseModel):
    """Citizen account registration payload."""

    name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=10, max_length=16)
    otpVerificationToken: str = Field(..., min_length=16)
    email: EmailStr | None = None
    password: str = Field(..., min_length=8, max_length=72)
    confirmPassword: str = Field(..., min_length=8, max_length=72)
    age: int | None = Field(default=None, ge=1, le=120)
    isDisabled: bool = False


class CitizenLoginRequest(BaseModel):
    """Citizen phone + password login payload."""

    phone: str = Field(..., min_length=10, max_length=16)
    password: str = Field(..., min_length=1, max_length=72)


class OfficerRegisterRequest(BaseModel):
    """Officer self-registration payload (starts unapproved)."""

    employeeId: str = Field(..., min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_\-]+$")
    name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=10, max_length=16)
    otpVerificationToken: str = Field(..., min_length=16)
    departmentId: str = Field(..., min_length=12, max_length=32)
    serviceIds: list[str] = Field(..., min_length=1)
    locationId: str = Field(..., min_length=12, max_length=32)
    counterNumber: int | None = Field(default=None, ge=1, le=50)
    password: str = Field(..., min_length=8, max_length=72)
    confirmPassword: str = Field(..., min_length=8, max_length=72)


class OfficerLoginRequest(BaseModel):
    """Officer employeeId + password login payload."""

    employeeId: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=1, max_length=72)


class AdminLoginRequest(BaseModel):
    """Admin login via email/phone + password."""

    identifier: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=1, max_length=72)


class AuthTokenResponse(BaseModel):
    """Authenticated JWT response returned on successful login or citizen registration."""

    accessToken: str
    tokenType: str = "bearer"
    expiresInMinutes: int
    role: Literal["citizen", "officer", "admin"]
    user: dict[str, Any]
