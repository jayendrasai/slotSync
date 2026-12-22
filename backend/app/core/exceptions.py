"""Domain exception hierarchy and fail-closed FastAPI exception handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger, request_id_ctx

logger = get_logger("slotsync.errors")


class SlotSyncError(Exception):
    """Base application exception mapped to a deterministic HTTP error response."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str,
        *,
        error_code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if error_code is not None:
            self.error_code = error_code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}


class ValidationFailureError(SlotSyncError):
    status_code = 400
    error_code = "VALIDATION_ERROR"


class AuthenticationError(SlotSyncError):
    status_code = 401
    error_code = "AUTHENTICATION_FAILED"


class AuthorizationError(SlotSyncError):
    status_code = 403
    error_code = "FORBIDDEN"


class NotFoundError(SlotSyncError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(SlotSyncError):
    status_code = 409
    error_code = "CONFLICT"


class SlotFullError(SlotSyncError):
    status_code = 409
    error_code = "SLOT_FULL"


class GracePeriodActiveError(SlotSyncError):
    status_code = 409
    error_code = "GRACE_PERIOD_ACTIVE"


class RateLimitError(SlotSyncError):
    status_code = 429
    error_code = "RATE_LIMITED"


class DatabaseUnavailableError(SlotSyncError):
    status_code = 503
    error_code = "SERVICE_UNAVAILABLE"


def _error_payload(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "requestId": request_id_ctx.get(),
            "details": details or {},
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register fail-closed handlers returning consistent JSON envelopes."""

    @app.exception_handler(SlotSyncError)
    async def handle_slotsync_error(_: Request, exc: SlotSyncError) -> JSONResponse:
        logger.warning(
            "domain_error",
            extra={
                "error_code": exc.error_code,
                "status_code": exc.status_code,
                "error_message": exc.message,
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.error_code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        sanitized_errors = [
            {
                "field": ".".join(str(loc) for loc in err.get("loc", []) if loc != "body"),
                "message": err.get("msg", "Invalid value"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=_error_payload("INVALID_INPUT", "Request validation failed.", {"fields": sanitized_errors}),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled_exception",
            extra={"path": request.url.path, "method": request.method, "exc_type": type(exc).__name__},
        )
        # Fail closed: never leak stack traces or internal secrets to callers.
        return JSONResponse(
            status_code=500,
            content=_error_payload("INTERNAL_ERROR", "An unexpected error occurred. Please try again."),
        )
