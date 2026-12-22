"""Public/citizen catalog discovery endpoints (locations, departments, services, slots)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import AppContainer, get_container
from app.schemas.catalog import (
    DepartmentResponse,
    LocationResponse,
    ServiceResponse,
    ServiceSlotsResponse,
)

router = APIRouter(tags=["catalog"])


@router.get("/locations", response_model=list[LocationResponse])
async def list_locations(
    container: AppContainer = Depends(get_container),
) -> list[dict[str, Any]]:
    """List supported government office locations (used by Citizen filters & Officer signup)."""
    return await container.catalog.list_locations()


@router.get("/departments", response_model=list[DepartmentResponse])
async def list_departments(
    locationId: str | None = Query(default=None),
    container: AppContainer = Depends(get_container),
) -> list[dict[str, Any]]:
    """List all 6 government departments with live counter counts and ML avg wait."""
    return await container.catalog.list_departments(location_id=locationId)


@router.get("/departments/{dept_id}/services", response_model=list[ServiceResponse])
async def list_department_services(
    dept_id: str,
    locationId: str | None = Query(default=None),
    container: AppContainer = Depends(get_container),
) -> list[dict[str, Any]]:
    """List services for a department with active counter counts and ML ETA."""
    return await container.catalog.list_department_services(dept_id, location_id=locationId)


@router.get("/services/{service_id}", response_model=ServiceResponse)
async def get_service_details(
    service_id: str,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Fetch metadata, docs checklist, form fields, and live ML ETA for a service."""
    return await container.catalog.get_service(service_id)


@router.get("/services/{service_id}/slots", response_model=ServiceSlotsResponse)
async def get_service_slots(
    service_id: str,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Return 4-day booking window slots with live remaining seats and ML predicted wait."""
    return await container.catalog.get_service_slots(service_id)
