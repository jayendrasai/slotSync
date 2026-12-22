"""Citizen profile DTOs."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class UserProfileResponse(BaseModel):
    """Sanitized citizen/admin user profile."""

    id: str
    name: str
    phone: str
    isPhoneVerified: bool
    email: str | None = None
    age: int | None = None
    isDisabled: bool = False
    priorityTier: int
    priorityReason: str
    role: str
    createdAt: str


class UserProfileUpdateRequest(BaseModel):
    """Editable citizen profile fields on UserInfo page."""

    name: str | None = Field(default=None, min_length=2, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=10, max_length=16)
    otpVerificationToken: str | None = None
    age: int | None = Field(default=None, ge=1, le=120)
    isDisabled: bool | None = None
    currentPassword: str | None = Field(default=None, max_length=72)
    newPassword: str | None = Field(default=None, min_length=8, max_length=72)
    confirmNewPassword: str | None = Field(default=None, min_length=8, max_length=72)
