"""Health probe and observability metrics endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import AppContainer, get_container
from app.core.metrics import metrics

router = APIRouter(tags=["observability"])


@router.get("/health/live")
async def health_live() -> dict[str, str]:
    """Liveness probe indicating the FastAPI event loop is responsive."""
    return {"status": "alive"}


@router.get("/health/ready")
async def health_ready(
    response: Response,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Readiness probe verifying MongoDB ping and loaded ML model."""
    db_ok = await container.db_manager.ping() if hasattr(container, "db_manager") else True
    ml_ok = container.ml_service.is_ready
    ready = db_ok and ml_ok
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ready" if ready else "degraded",
        "checks": {
            "database": "ok" if db_ok else "unavailable",
            "mlModel": "ok" if ml_ok else "missing",
        },
        "storageMode": container.settings.storage_mode,
    }


@router.get("/metrics")
async def get_metrics() -> dict[str, Any]:
    """Return lightweight in-process observability metrics."""
    return metrics.snapshot()
