"""Admin governance, KPIs, service management, ML lab, and audit log endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AppContainer, CurrentActor, get_client_ip, get_container, require_admin
from app.schemas.admin import (
    AuditLogResponse,
    OfficerApprovalRequest,
    ServiceCreateRequest,
    ServiceUpdateRequest,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/officers")
async def list_officers(
    _: CurrentActor = Depends(require_admin),
    container: AppContainer = Depends(get_container),
) -> list[dict[str, Any]]:
    """List pending and approved officers across all departments and locations."""
    return await container.admin.list_officers()


@router.patch("/officers/{officer_id}/approve")
async def approve_or_revoke_officer(
    officer_id: str,
    payload: OfficerApprovalRequest,
    actor: CurrentActor = Depends(require_admin),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Approve or revoke an officer account (triggers adaptive reschedule if revoked)."""
    return await container.admin.approve_officer(
        admin_id=actor.user_id,
        officer_id=officer_id,
        payload=payload,
        ip_address=ip,
    )


@router.get("/analytics")
async def get_analytics(
    _: CurrentActor = Depends(require_admin),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Return live KPIs, department breakdowns, wait times, and ML metrics."""
    return await container.admin.get_analytics()


@router.get("/services")
async def list_admin_services(
    _: CurrentActor = Depends(require_admin),
    container: AppContainer = Depends(get_container),
) -> list[dict[str, Any]]:
    """List all services across all locations for governance."""
    return await container.admin.list_services()


@router.post("/services", status_code=status.HTTP_201_CREATED)
async def create_service(
    payload: ServiceCreateRequest,
    actor: CurrentActor = Depends(require_admin),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Create a new pooled service under a department and location."""
    return await container.admin.create_service(
        admin_id=actor.user_id,
        payload=payload,
        ip_address=ip,
    )


@router.patch("/services/{service_id}")
async def update_service(
    service_id: str,
    payload: ServiceUpdateRequest,
    actor: CurrentActor = Depends(require_admin),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Update service metadata, required docs, processing duration, or capacity."""
    return await container.admin.update_service(
        admin_id=actor.user_id,
        service_id=service_id,
        payload=payload,
        ip_address=ip,
    )


@router.get("/ml/metrics")
async def get_ml_metrics(
    _: CurrentActor = Depends(require_admin),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Return GradientBoostingRegressor MAE, RMSE, R², and feature importances."""
    return container.ml_service.metadata


@router.post("/ml/retrain")
async def retrain_ml_model(
    actor: CurrentActor = Depends(require_admin),
    ip: str | None = Depends(get_client_ip),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Retrain ML model incorporating real completed booking wait logs."""
    return await container.admin.retrain_ml_model(admin_id=actor.user_id, ip_address=ip)


@router.get("/audit-logs", response_model=list[AuditLogResponse])
async def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=250),
    _: CurrentActor = Depends(require_admin),
    container: AppContainer = Depends(get_container),
) -> list[dict[str, Any]]:
    """Return recent scrubbed audit log entries."""
    return await container.admin.list_audit_logs(limit=limit)
