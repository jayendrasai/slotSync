"""Officer daily attendance, pooled counter dispatch, completion, and no-show handling."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument

from app.core.config import Settings
from app.core.constants import AttendanceStatus, BookingStatus, SLOT_MAP
from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    GracePeriodActiveError,
    NotFoundError,
    ValidationFailureError,
)
from app.core.metrics import metrics
from app.core.security import local_today_str, utc_now
from app.schemas.common import to_object_id
from app.schemas.officer import AttendanceRequest, CallNextRequest, NoShowRequest
from app.services.audit_service import AuditService
from app.services.booking_service import BookingService
from app.services.notification_service import NotificationService
from app.services.otp_service import ensure_utc
from app.services.scheduler_service import AdaptiveSchedulerService


class OfficerService:
    """Pooled service queue operations restricted to approved, checked-in officers."""

    def __init__(
        self,
        db: Any,
        settings: Settings,
        scheduler: AdaptiveSchedulerService,
        booking_service: BookingService,
        notifications: NotificationService,
        audit: AuditService,
    ) -> None:
        self._db = db
        self._settings = settings
        self._scheduler = scheduler
        self._bookings = booking_service
        self._notifications = notifications
        self._audit = audit

    async def _get_officer(self, officer_id: str) -> dict[str, Any]:
        oid = to_object_id(officer_id)
        if oid is None:
            raise NotFoundError("Officer account not found.")
        officer = await self._db.officers.find_one({"_id": oid})
        if not officer:
            raise NotFoundError("Officer account not found.")
        if not officer.get("isApproved", False):
            raise AuthorizationError("Officer account is not approved.")
        return officer

    async def get_profile(self, officer_id: str) -> dict[str, Any]:
        officer = await self._get_officer(officer_id)
        dept = await self._db.departments.find_one({"_id": officer["departmentId"]})
        loc = await self._db.locations.find_one({"_id": officer["locationId"]})
        services = await self._db.services.find({"_id": {"$in": officer.get("serviceIds", [])}}).to_list(length=50)
        att = officer.get("dailyAttendance") or {}
        today = local_today_str(self._settings.app_timezone)
        checked_in_today = att.get("date") == today and att.get("status") is not None
        check_in_dt = att.get("checkInTime")
        if hasattr(check_in_dt, "isoformat"):
            check_in_dt = ensure_utc(check_in_dt).isoformat()
        return {
            "id": str(officer["_id"]),
            "employeeId": officer["employeeId"],
            "name": officer["name"],
            "phone": officer["phone"],
            "counterNumber": officer.get("counterNumber"),
            "departmentId": str(officer["departmentId"]),
            "departmentName": dept["name"] if dept else "",
            "locationId": str(officer["locationId"]),
            "locationName": loc["name"] if loc else "",
            "services": [
                {
                    "id": str(s["_id"]),
                    "serviceName": s["serviceName"],
                    "serviceCode": s["serviceCode"],
                    "avgProcessingMinutes": round(float(s.get("avgProcessingMinutes", 6.5)), 2),
                }
                for s in services
            ],
            "isApproved": True,
            "checkedInToday": checked_in_today,
            "dailyAttendance": {
                "date": att.get("date"),
                "status": att.get("status"),
                "checkInTime": check_in_dt,
            }
            if att
            else None,
        }

    async def submit_attendance(
        self,
        *,
        officer_id: str,
        payload: AttendanceRequest,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        officer = await self._get_officer(officer_id)
        target_date = payload.date or local_today_str(self._settings.app_timezone)
        now = utc_now()

        await self._db.officers.update_one(
            {"_id": officer["_id"]},
            {
                "$set": {
                    "dailyAttendance": {
                        "date": target_date,
                        "status": payload.status,
                        "checkInTime": now,
                    },
                    "updatedAt": now,
                }
            },
        )
        officer_updated = await self._db.officers.find_one({"_id": officer["_id"]})

        affected_slots: list[dict[str, Any]] = []
        overflow_count = 0

        if payload.status == AttendanceStatus.ABSENT.value:
            res = await self._scheduler.handle_officer_absence(
                officer=officer_updated,
                date_str=target_date,
                actor_id=officer_id,
                actor_role="officer",
                ip_address=ip_address,
            )
            affected_slots = res["affectedSlots"]
            overflow_count = res["overflowBookingsCount"]
        else:
            # Capacity may have restored — sync all assigned services for the date.
            for svc_oid in officer_updated.get("serviceIds", []):
                svc = await self._db.services.find_one({"_id": svc_oid})
                if not svc:
                    continue
                for slot_period, slot_def in SLOT_MAP.items():
                    if slot_def.is_lunch_break:
                        continue
                    sched = await self._scheduler.get_or_sync_slot_schedule(
                        location_id=officer_updated["locationId"],
                        service=svc,
                        date_str=target_date,
                        slot_period=slot_period,
                    )
                    await self._notifications.broadcast_slot_capacity_changed(
                        location_id=str(officer_updated["locationId"]),
                        service_id=str(svc_oid),
                        date=target_date,
                        slot_period=slot_period,
                        active_officers_count=sched["activeOfficersCount"],
                        max_capacity=sched["maxCapacity"],
                        booked_count=sched["bookedCount"],
                    )

        await self._audit.log(
            actor_id=officer_id,
            actor_role="officer",
            action="OFFICER_ATTENDANCE_UPDATED",
            resource_type="officer",
            resource_id=officer_id,
            metadata={"date": target_date, "status": payload.status, "overflowCount": overflow_count},
            ip_address=ip_address,
        )

        return {
            "date": target_date,
            "status": payload.status,
            "checkInTime": now.isoformat(),
            "affectedSlots": affected_slots,
            "overflowBookingsCount": overflow_count,
        }

    async def get_queue(
        self,
        *,
        officer_id: str,
        service_id: str | None = None,
        appointment_date: str | None = None,
        slot_period: str | None = None,
    ) -> dict[str, Any]:
        officer = await self._get_officer(officer_id)
        today = local_today_str(self._settings.app_timezone)
        target_date = appointment_date or today
        assigned_sids: list[ObjectId] = list(officer.get("serviceIds", []))

        query: dict[str, Any] = {
            "locationId": officer["locationId"],
            "appointmentDate": target_date,
            "serviceId": {"$in": assigned_sids},
        }
        if service_id:
            s_oid = to_object_id(service_id)
            if s_oid is None or s_oid not in assigned_sids:
                raise AuthorizationError("Selected service is not assigned to your counter.")
            query["serviceId"] = s_oid
        if slot_period:
            query["slotPeriod"] = slot_period

        docs = await self._db.bookings.find(
            query,
            sort=[("status", 1), ("queuePosition", 1), ("createdAt", 1)],
        ).to_list(length=300)

        # Put in_progress first, then confirmed by queuePosition, then reschedule_required, then completed/no_show.
        status_rank = {
            BookingStatus.IN_PROGRESS.value: 0,
            BookingStatus.CONFIRMED.value: 1,
            BookingStatus.RESCHEDULE_REQUIRED.value: 2,
            BookingStatus.COMPLETED.value: 3,
            BookingStatus.NO_SHOW.value: 4,
            BookingStatus.CANCELLED.value: 5,
        }
        docs.sort(
            key=lambda d: (
                status_rank.get(d["status"], 9),
                d.get("queuePosition") if d.get("queuePosition") is not None else 9999,
                ensure_utc(d.get("createdAt")) or utc_now(),
            )
        )

        items = [await self._bookings.serialize_booking(doc) for doc in docs]
        att = officer.get("dailyAttendance") or {}

        # Active capacity summary for requested slot/service.
        capacity_summary: dict[str, Any] | None = None
        if service_id and slot_period and slot_period in SLOT_MAP and not SLOT_MAP[slot_period].is_lunch_break:
            svc = await self._db.services.find_one({"_id": to_object_id(service_id)})
            if svc:
                sched = await self._scheduler.get_or_sync_slot_schedule(
                    location_id=officer["locationId"],
                    service=svc,
                    date_str=target_date,
                    slot_period=slot_period,
                )
                capacity_summary = {
                    "activeOfficersCount": sched["activeOfficersCount"],
                    "maxCapacity": sched["maxCapacity"],
                    "bookedCount": sched["bookedCount"],
                    "seatsLeft": max(0, sched["maxCapacity"] - sched["bookedCount"]),
                }

        return {
            "date": target_date,
            "officerAttendance": att if att.get("date") == today else None,
            "capacity": capacity_summary,
            "gracePeriodSeconds": self._settings.no_show_grace_seconds,
            "allowGraceOverride": self._settings.allow_grace_override,
            "bookings": items,
        }

    async def call_next(
        self,
        *,
        officer_id: str,
        payload: CallNextRequest,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        officer = await self._get_officer(officer_id)
        today = local_today_str(self._settings.app_timezone)
        att = officer.get("dailyAttendance") or {}
        if att.get("date") != today or att.get("status") != AttendanceStatus.AVAILABLE.value:
            raise ConflictError("You must mark your daily attendance as 'available' before calling tokens.")

        assigned_sids: list[ObjectId] = list(officer.get("serviceIds", []))
        if not assigned_sids:
            raise ConflictError("No services are assigned to your counter.")

        target_date = payload.appointmentDate or today
        filter_q: dict[str, Any] = {
            "locationId": officer["locationId"],
            "appointmentDate": target_date,
            "status": BookingStatus.CONFIRMED.value,
            "serviceId": {"$in": assigned_sids},
        }
        if payload.serviceId:
            s_oid = to_object_id(payload.serviceId)
            if s_oid is None or s_oid not in assigned_sids:
                raise AuthorizationError("Selected service is not assigned to your counter.")
            filter_q["serviceId"] = s_oid
        if payload.slotPeriod:
            filter_q["slotPeriod"] = payload.slotPeriod

        now = utc_now()
        # Atomically claim the top waiting token in the pool (zero double-calling across officers).
        claimed = await self._db.bookings.find_one_and_update(
            filter_q,
            {
                "$set": {
                    "status": BookingStatus.IN_PROGRESS.value,
                    "assignedOfficerId": officer["_id"],
                    "calledAt": now,
                    "updatedAt": now,
                }
            },
            sort=[("slotPeriod", 1), ("queuePosition", 1), ("createdAt", 1)],
            return_document=ReturnDocument.AFTER,
        )
        if not claimed:
            raise NotFoundError("No waiting citizens in the selected queue.")

        svc = await self._db.services.find_one({"_id": claimed["serviceId"]})
        if svc:
            await self._scheduler.recompute_queue_and_broadcast(
                location_id=officer["locationId"],
                service=svc,
                date_str=claimed["appointmentDate"],
                slot_period=claimed["slotPeriod"],
                reason="TOKEN_CALLED",
            )

        serialized = await self._bookings.serialize_booking(claimed)
        await self._notifications.broadcast_token_called(
            location_id=str(officer["locationId"]),
            service_id=str(claimed["serviceId"]),
            date=claimed["appointmentDate"],
            slot_period=claimed["slotPeriod"],
            booking=serialized,
            counter_number=officer.get("counterNumber"),
        )
        await self._notifications.notify_your_turn(
            str(claimed["citizenId"]),
            serialized,
            officer.get("counterNumber"),
        )
        metrics.inc("tokens_called_total")
        await self._audit.log(
            actor_id=officer_id,
            actor_role="officer",
            action="TOKEN_CALLED",
            resource_type="booking",
            resource_id=serialized["id"],
            metadata={"tokenNumber": serialized["tokenNumber"], "counterNumber": officer.get("counterNumber")},
            ip_address=ip_address,
        )
        return serialized

    async def complete_booking(
        self,
        *,
        officer_id: str,
        booking_id: str,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        officer = await self._get_officer(officer_id)
        b_oid = to_object_id(booking_id)
        if b_oid is None:
            raise ValidationFailureError("Invalid booking ID.")
        doc = await self._db.bookings.find_one({"_id": b_oid})
        if not doc:
            raise NotFoundError("Booking not found.")
        if doc["serviceId"] not in officer.get("serviceIds", []) or doc["locationId"] != officer["locationId"]:
            raise AuthorizationError("Booking does not belong to your assigned service pool.")
        if doc["status"] != BookingStatus.IN_PROGRESS.value:
            raise ConflictError("Only an in-progress token can be marked completed.")

        now = utc_now()
        called_at = ensure_utc(doc.get("calledAt")) or now
        created_at = ensure_utc(doc.get("createdAt")) or now
        proc_minutes = max(0.5, min(60.0, (now - called_at).total_seconds() / 60.0))
        actual_wait_min = max(0.0, round((called_at - created_at).total_seconds() / 60.0, 2))

        await self._db.bookings.update_one(
            {"_id": b_oid},
            {
                "$set": {
                    "status": BookingStatus.COMPLETED.value,
                    "queuePosition": None,
                    "completedAt": now,
                    "processingMinutes": round(proc_minutes, 2),
                    "actualWaitMinutes": actual_wait_min,
                    "updatedAt": now,
                }
            },
        )

        # Update rolling exponential moving average processing duration (D) on the service.
        svc = await self._db.services.find_one({"_id": doc["serviceId"]})
        if svc:
            old_avg = float(svc.get("avgProcessingMinutes", 6.5))
            new_avg = round(0.8 * old_avg + 0.2 * proc_minutes, 2)
            await self._db.services.update_one(
                {"_id": svc["_id"]},
                {"$set": {"avgProcessingMinutes": new_avg, "updatedAt": now}},
            )
            svc["avgProcessingMinutes"] = new_avg
            await self._scheduler.recompute_queue_and_broadcast(
                location_id=doc["locationId"],
                service=svc,
                date_str=doc["appointmentDate"],
                slot_period=doc["slotPeriod"],
                reason="TOKEN_COMPLETED",
            )

        updated = await self._db.bookings.find_one({"_id": b_oid})
        serialized = await self._bookings.serialize_booking(updated)
        metrics.inc("tokens_completed_total")
        await self._audit.log(
            actor_id=officer_id,
            actor_role="officer",
            action="TOKEN_COMPLETED",
            resource_type="booking",
            resource_id=booking_id,
            metadata={"tokenNumber": serialized["tokenNumber"], "processingMinutes": round(proc_minutes, 2)},
            ip_address=ip_address,
        )
        return serialized

    async def mark_no_show(
        self,
        *,
        officer_id: str,
        booking_id: str,
        payload: NoShowRequest,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        officer = await self._get_officer(officer_id)
        b_oid = to_object_id(booking_id)
        if b_oid is None:
            raise ValidationFailureError("Invalid booking ID.")
        doc = await self._db.bookings.find_one({"_id": b_oid})
        if not doc:
            raise NotFoundError("Booking not found.")
        if doc["serviceId"] not in officer.get("serviceIds", []) or doc["locationId"] != officer["locationId"]:
            raise AuthorizationError("Booking does not belong to your assigned service pool.")
        if doc["status"] != BookingStatus.IN_PROGRESS.value:
            raise ConflictError("Only a called (in-progress) token can be marked no-show.")

        now = utc_now()
        called_at = ensure_utc(doc.get("calledAt")) or now
        elapsed_s = (now - called_at).total_seconds()
        remaining_s = max(0, int(round(self._settings.no_show_grace_seconds - elapsed_s)))

        if remaining_s > 0:
            if not (self._settings.allow_grace_override and payload.overrideGrace):
                raise GracePeriodActiveError(
                    f"5-minute grace period is still active ({remaining_s}s remaining).",
                    details={"graceRemainingSeconds": remaining_s},
                )

        await self._db.bookings.update_one(
            {"_id": b_oid},
            {
                "$set": {
                    "status": BookingStatus.NO_SHOW.value,
                    "queuePosition": None,
                    "noShowAt": now,
                    "noShowReason": payload.reason or "Citizen absent after counter call",
                    "updatedAt": now,
                }
            },
        )

        svc = await self._db.services.find_one({"_id": doc["serviceId"]})
        if svc:
            await self._scheduler.recompute_queue_and_broadcast(
                location_id=doc["locationId"],
                service=svc,
                date_str=doc["appointmentDate"],
                slot_period=doc["slotPeriod"],
                reason="TOKEN_NO_SHOW",
            )

        updated = await self._db.bookings.find_one({"_id": b_oid})
        serialized = await self._bookings.serialize_booking(updated)
        metrics.inc("tokens_no_show_total")
        await self._audit.log(
            actor_id=officer_id,
            actor_role="officer",
            action="TOKEN_NO_SHOW",
            resource_type="booking",
            resource_id=booking_id,
            metadata={
                "tokenNumber": serialized["tokenNumber"],
                "graceOverridden": bool(remaining_s > 0 and payload.overrideGrace),
                "graceRemainingSeconds": remaining_s,
            },
            ip_address=ip_address,
        )
        return serialized
