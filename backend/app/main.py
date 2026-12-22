"""SlotSync FastAPI application entrypoint with DI lifespan and observability middleware."""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import AppContainer
from app.api.v1 import health, ws
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger, request_id_ctx
from app.core.metrics import metrics
from app.db.client import DatabaseManager
from app.db.indexes import ensure_indexes
from app.ml.model_service import WaitTimeModelService
from app.services.admin_service import AdminService
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService
from app.services.booking_service import BookingService
from app.services.catalog_service import CatalogService
from app.services.notification_service import NotificationService
from app.services.officer_service import OfficerService
from app.services.otp_service import OtpService
from app.services.priority_queue import PriorityBookingCoordinator
from app.services.scheduler_service import AdaptiveSchedulerService
from app.ws.manager import ConnectionManager

logger = get_logger("slotsync.app")


def build_container(settings: Settings, db_manager: DatabaseManager, ml_service: WaitTimeModelService) -> AppContainer:
    """Assemble all application services with explicit dependency injection."""
    db = db_manager.db
    ws_manager = ConnectionManager()
    priority_lock = PriorityBookingCoordinator(batch_window_ms=settings.booking_batch_window_ms)
    audit = AuditService(db)
    notifications = NotificationService(ws_manager)
    otp = OtpService(db, settings)
    scheduler = AdaptiveSchedulerService(db, settings, ml_service, notifications, audit)
    auth = AuthService(db, settings, otp, audit)
    catalog = CatalogService(db, settings, ml_service, scheduler)
    bookings = BookingService(db, settings, ml_service, scheduler, priority_lock, notifications, audit)
    officers = OfficerService(db, settings, scheduler, bookings, notifications, audit)
    admin = AdminService(db, settings, ml_service, scheduler, audit)

    container = AppContainer(
        settings=settings,
        db=db,
        ml_service=ml_service,
        ws_manager=ws_manager,
        priority_lock=priority_lock,
        audit=audit,
        notifications=notifications,
        otp=otp,
        scheduler=scheduler,
        auth=auth,
        catalog=catalog,
        bookings=bookings,
        officers=officers,
        admin=admin,
    )
    container.db_manager = db_manager  # type: ignore[attr-defined]
    return container


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Application factory supporting isolated testing configurations."""
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        db_manager = DatabaseManager(settings)
        await db_manager.connect()
        if settings.auto_create_indexes:
            await ensure_indexes(db_manager.db)

        ml_service = WaitTimeModelService(
            model_path=settings.ml_model_path,
            metadata_path=settings.ml_metadata_path,
            synthetic_samples=settings.ml_synthetic_samples,
        )
        ml_service.ensure_loaded()

        app.state.container = build_container(settings, db_manager, ml_service)
        logger.info("slotsync_started", extra={"env": settings.env, "storage_mode": settings.storage_mode})
        try:
            yield
        finally:
            await app.state.container.priority_lock.shutdown()
            await db_manager.close()
            logger.info("slotsync_stopped")

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="ML-Driven Queue Prediction and Adaptive Scheduling System for Indian Government Offices.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    @app.middleware("http")
    async def observability_middleware(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        req_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_ctx.set(req_id)
        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            metrics.inc("http_requests_total")
            metrics.inc(f"http_status_{status_code // 100}xx_total")
            metrics.observe_ms("http_request_duration_ms", elapsed_ms)
            # Never log raw query strings (may contain WS tokens on upgrade attempts).
            logger.info(
                "http_request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": round(elapsed_ms, 2),
                },
            )
            request_id_ctx.reset(token)

    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(api_router)
    app.include_router(ws.router)

    return app


app = create_app()
