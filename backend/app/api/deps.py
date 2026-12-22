"""Dependency injection providers and RBAC authentication guards."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings
from app.core.constants import UserRole
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import decode_access_token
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

_bearer = HTTPBearer(auto_error=False)


@dataclass
class CurrentActor:
    """Authenticated caller identity extracted from a verified JWT."""

    user_id: str
    role: UserRole
    name: str
    claims: dict[str, Any]


@dataclass
class AppContainer:
    """Central dependency container stored on `app.state`."""

    settings: Settings
    db: Any
    ml_service: WaitTimeModelService
    ws_manager: ConnectionManager
    priority_lock: PriorityBookingCoordinator
    audit: AuditService
    notifications: NotificationService
    otp: OtpService
    scheduler: AdaptiveSchedulerService
    auth: AuthService
    catalog: CatalogService
    bookings: BookingService
    officers: OfficerService
    admin: AdminService


def get_container(request: Request) -> AppContainer:
    return request.app.state.container


def get_client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


async def get_current_actor(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    container: AppContainer = Depends(get_container),
) -> CurrentActor:
    """Verify Authorization Bearer JWT and return typed caller identity."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Authentication credentials are required.")
    claims = decode_access_token(credentials.credentials, container.settings)
    try:
        role = UserRole(claims["role"])
    except ValueError as exc:
        raise AuthenticationError("Unsupported role claim in token.") from exc
    return CurrentActor(
        user_id=str(claims["sub"]),
        role=role,
        name=str(claims.get("name", "")),
        claims=claims,
    )


def require_roles(*allowed_roles: UserRole) -> Callable[..., Any]:
    """Build a strict RBAC dependency rejecting callers outside `allowed_roles`."""

    async def _guard(actor: CurrentActor = Depends(get_current_actor)) -> CurrentActor:
        if actor.role not in allowed_roles:
            raise AuthorizationError("You do not have permission to perform this action.")
        return actor

    return _guard


require_citizen = require_roles(UserRole.CITIZEN)
require_officer = require_roles(UserRole.OFFICER)
require_admin = require_roles(UserRole.ADMIN)
require_authenticated = require_roles(UserRole.CITIZEN, UserRole.OFFICER, UserRole.ADMIN)
