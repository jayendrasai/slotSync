"""Officer dashboard, attendance, and queue action schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class AttendanceRequest(BaseModel):
    """Daily availability check-in/update submitted by an officer."""

    status: Literal["available", "absent", "on_break"]
    date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class AttendanceResponse(BaseModel):
    """Result of attendance submission including any adaptive rescheduling impact."""

    date: str
    status: str
    checkInTime: str
    affectedSlots: list[dict] = Field(default_factory=list)
    overflowBookingsCount: int = 0


class CallNextRequest(BaseModel):
    """Request to atomically claim the top waiting token in an officer's service pool."""

    serviceId: str | None = None
    appointmentDate: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    slotPeriod: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}-\d{2}:\d{2}$")


class NoShowRequest(BaseModel):
    """Mark an in-progress token as no-show (respecting 5-min grace period unless overridden)."""

    overrideGrace: bool = False
    reason: str | None = Field(default=None, max_length=200)
