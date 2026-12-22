"""Audit logging service persisting scrubbed records for sensitive operations."""

from __future__ import annotations

from typing import Any

from app.core.logging import get_logger, request_id_ctx, scrub_sensitive
from app.core.security import utc_now

logger = get_logger("slotsync.audit")


class AuditService:
    """Writes immutable audit trail entries into the `audit_logs` collection."""

    def __init__(self, db: Any) -> None:
        self._db = db

    async def log(
        self,
        *,
        actor_id: str,
        actor_role: str,
        action: str,
        resource_type: str,
        resource_id: str,
        metadata: dict[str, Any] | None = None,
        ip_address: str | None = None,
    ) -> None:
        """Record a sensitive or state-changing operation."""
        clean_meta = scrub_sensitive(metadata or {})
        entry = {
            "actorId": actor_id,
            "actorRole": actor_role,
            "action": action,
            "resourceType": resource_type,
            "resourceId": resource_id,
            "metadata": clean_meta,
            "requestId": request_id_ctx.get(),
            "ipAddress": ip_address,
            "timestamp": utc_now(),
        }
        try:
            await self._db.audit_logs.insert_one(entry)
        except Exception as exc:
            # Never silently ignore audit failures in production logging.
            logger.error("audit_log_write_failed", extra={"action": action, "error": str(exc)})
        logger.info(
            "audit_event",
            extra={
                "actor_id": actor_id,
                "actor_role": actor_role,
                "action": action,
                "resource_type": resource_type,
                "resource_id": resource_id,
            },
        )
