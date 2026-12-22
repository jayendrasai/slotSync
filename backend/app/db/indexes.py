"""Drafted MongoDB index definitions for SlotSync collections.

Executed only when `AUTO_CREATE_INDEXES=true` or explicitly run by an operator.
"""

from __future__ import annotations

from typing import Any

from pymongo import ASCENDING, DESCENDING

from app.core.logging import get_logger

logger = get_logger("slotsync.db.indexes")


async def ensure_indexes(db: Any) -> None:
    """Create unique, compound, and TTL indexes across all collections."""
    # Users (Citizens & Admins)
    await db.users.create_index([("phone", ASCENDING)], unique=True, name="uniq_users_phone")
    await db.users.create_index(
        [("email", ASCENDING)],
        unique=True,
        sparse=True,
        name="uniq_users_email_sparse",
    )

    # Locations & Departments
    await db.locations.create_index([("code", ASCENDING)], unique=True, name="uniq_locations_code")
    await db.departments.create_index([("code", ASCENDING)], unique=True, name="uniq_departments_code")

    # Officers
    await db.officers.create_index([("employeeId", ASCENDING)], unique=True, name="uniq_officers_employee_id")
    await db.officers.create_index([("phone", ASCENDING)], unique=True, name="uniq_officers_phone")
    await db.officers.create_index(
        [("locationId", ASCENDING), ("departmentId", ASCENDING), ("isApproved", ASCENDING)],
        name="idx_officers_loc_dept_approved",
    )

    # Services
    await db.services.create_index(
        [("locationId", ASCENDING), ("serviceCode", ASCENDING)],
        unique=True,
        name="uniq_services_loc_code",
    )
    await db.services.create_index([("departmentId", ASCENDING)], name="idx_services_department")

    # Slot schedules (fast capacity lookups)
    await db.slot_schedules.create_index(
        [("locationId", ASCENDING), ("serviceId", ASCENDING), ("date", ASCENDING), ("slotPeriod", ASCENDING)],
        unique=True,
        name="uniq_slot_pool_window",
    )

    # Bookings (tokens, queue order, ML history)
    await db.bookings.create_index(
        [("locationId", ASCENDING), ("appointmentDate", ASCENDING), ("tokenNumber", ASCENDING)],
        unique=True,
        name="uniq_booking_token_per_day",
    )
    await db.bookings.create_index(
        [
            ("locationId", ASCENDING),
            ("serviceId", ASCENDING),
            ("appointmentDate", ASCENDING),
            ("slotPeriod", ASCENDING),
            ("status", ASCENDING),
            ("queuePosition", ASCENDING),
        ],
        name="idx_bookings_pool_queue",
    )
    await db.bookings.create_index(
        [("citizenId", ASCENDING), ("appointmentDate", DESCENDING)],
        name="idx_bookings_citizen_date",
    )

    # OTP verification codes (5-min TTL)
    await db.otp_codes.create_index([("expiresAt", ASCENDING)], expireAfterSeconds=0, name="ttl_otp_expires")
    await db.otp_codes.create_index([("phone", ASCENDING), ("purpose", ASCENDING)], name="idx_otp_phone_purpose")

    # Audit logs
    await db.audit_logs.create_index([("timestamp", DESCENDING)], name="idx_audit_ts_desc")
    await db.audit_logs.create_index([("actorId", ASCENDING), ("action", ASCENDING)], name="idx_audit_actor_action")

    logger.info("mongodb_indexes_ensured")
