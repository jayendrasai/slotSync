"""Booking, token, and adaptive rescheduling schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class CreateBookingRequest(BaseModel):
    """Citizen booking creation payload."""

    serviceId: str = Field(..., min_length=12, max_length=32)
    locationId: str = Field(..., min_length=12, max_length=32)
    appointmentDate: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    slotPeriod: str = Field(..., pattern=r"^\d{2}:\d{2}-\d{2}:\d{2}$")

    # Auto-filled editable profile overrides
    applicantName: str = Field(..., min_length=2, max_length=100)
    applicantPhone: str = Field(..., min_length=10, max_length=16)
    applicantAge: int | None = Field(default=None, ge=1, le=120)
    applicantIsDisabled: bool = False
    updateProfile: bool = False

    # Service-specific fields (validated against service schema)
    serviceFormData: dict[str, Any] = Field(default_factory=dict)


class SuggestedSlotResponse(BaseModel):
    """Optimal alternative slot computed by the adaptive scheduler."""

    date: str
    slotPeriod: str
    displayLabel: str
    predictedWaitMinutes: int
    costScore: float
    seatsLeft: int
    reason: str
    suggestedAt: str


class BookingResponse(BaseModel):
    """Full citizen booking representation including live queue position and ML ETA."""

    id: str
    tokenNumber: str
    citizenId: str
    applicantName: str
    applicantPhone: str
    applicantAge: int | None = None
    applicantIsDisabled: bool = False
    serviceId: str
    serviceName: str
    serviceCode: str
    departmentName: str
    locationId: str
    locationName: str
    assignedOfficerId: str | None = None
    assignedCounterNumber: int | None = None
    appointmentDate: str
    slotPeriod: str
    slotDisplayLabel: str
    queuePosition: int | None = None
    peopleAhead: int = 0
    priorityTier: int
    priorityReason: str
    serviceFormData: dict[str, Any] = Field(default_factory=dict)
    status: str
    predictedWaitMinutes: int
    actualWaitMinutes: float | None = None
    suggestedSlot: SuggestedSlotResponse | None = None
    rescheduleReason: str | None = None
    calledAt: str | None = None
    completedAt: str | None = None
    graceEndsAt: str | None = None
    createdAt: str


class RescheduleBookingRequest(BaseModel):
    """Move a booking either via 1-tap suggested slot acceptance or explicit selection."""

    acceptSuggested: bool = False
    appointmentDate: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    slotPeriod: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}-\d{2}:\d{2}$")
