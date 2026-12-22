"""Admin governance, service management, ML, and analytics schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class OfficerApprovalRequest(BaseModel):
    """Approve or revoke an officer account."""

    isApproved: bool
    counterNumber: int | None = Field(default=None, ge=1, le=50)
    note: str | None = Field(default=None, max_length=200)


class ServiceCreateRequest(BaseModel):
    """Admin request to add a new pooled service under a department and location."""

    departmentId: str = Field(..., min_length=12, max_length=32)
    locationId: str = Field(..., min_length=12, max_length=32)
    serviceName: str = Field(..., min_length=2, max_length=100)
    serviceCode: str = Field(..., min_length=3, max_length=12, pattern=r"^[A-Z0-9\-]+$")
    description: str = Field(default="", max_length=300)
    requiredDocs: list[str] = Field(default_factory=list)
    avgProcessingMinutes: float = Field(default=8.0, ge=1.0, le=90.0)
    slotCapacityPerOfficer: int = Field(default=15, ge=1, le=100)


class ServiceUpdateRequest(BaseModel):
    """Admin update for an existing service."""

    serviceName: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=300)
    requiredDocs: list[str] | None = None
    avgProcessingMinutes: float | None = Field(default=None, ge=1.0, le=90.0)
    slotCapacityPerOfficer: int | None = Field(default=None, ge=1, le=100)
    isActive: bool | None = None


class AuditLogResponse(BaseModel):
    """Sanitized audit trail row."""

    id: str
    actorId: str
    actorRole: str
    action: str
    resourceType: str
    resourceId: str
    metadata: dict[str, Any]
    requestId: str
    ipAddress: str | None = None
    timestamp: str
