"""Catalog schemas for locations, departments, services, and 4-day slots."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class LocationResponse(BaseModel):
    """Government office location."""

    id: str
    code: str
    name: str
    district: str
    state: str


class DepartmentResponse(BaseModel):
    """Government department summary card."""

    id: str
    code: str
    name: str
    description: str
    icon: str
    serviceCount: int
    activeOfficersCount: int
    avgPredictedWaitMinutes: int


class ServiceResponse(BaseModel):
    """Service metadata with live pooled capacity and ML wait estimate."""

    id: str
    departmentId: str
    departmentName: str
    departmentCode: str
    serviceName: str
    serviceCode: str
    description: str
    locationId: str
    locationName: str
    requiredDocs: list[str]
    formFields: list[dict[str, Any]]
    avgProcessingMinutes: float
    slotCapacityPerOfficer: int
    activeCountersCount: int
    mlAvgWaitMinutes: int
    isActive: bool = True


class SlotItemResponse(BaseModel):
    """Single slot availability cell."""

    slotPeriod: str
    displayLabel: str
    isLunchBreak: bool
    isPast: bool = False
    activeOfficersCount: int
    maxCapacity: int
    bookedCount: int
    seatsLeft: int
    predictedWaitMinutes: int
    loadLevel: str  # low | moderate | high | full | lunch | past


class DaySlotsResponse(BaseModel):
    """All slots for one date within the 4-day window."""

    date: str
    dayLabel: str
    isToday: bool
    slots: list[SlotItemResponse]


class ServiceSlotsResponse(BaseModel):
    """4-day slot availability grid for a pooled service."""

    serviceId: str
    serviceName: str
    serviceCode: str
    departmentName: str
    locationId: str
    locationName: str
    activeOfficersCount: int
    avgProcessingMinutes: float
    slotCapacityPerOfficer: int
    days: list[DaySlotsResponse]
