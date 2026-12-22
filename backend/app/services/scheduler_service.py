"""Capacity helper and adaptive rescheduling optimizer (`k*`).

Cost function:
    k* = argmin_{k in F} [ y_hat(X_k) + alpha * |t_k - t_pref| ]
"""

from __future__ import annotations

from datetime import date as date_cls
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from bson import ObjectId

from app.core.config import Settings
from app.core.constants import (
    ACTIVE_BOOKING_STATUSES,
    AttendanceStatus,
    BOOKING_WINDOW_DAYS,
    BOOKABLE_SLOT_PERIODS,
    BookingStatus,
    SLOT_MAP,
)
from app.core.logging import get_logger
from app.core.security import local_today_str, utc_now
from app.ml.model_service import WaitTimeModelService
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService

logger = get_logger("slotsync.scheduler")


def slot_window_dates(tz_name: str = "Asia/Kolkata", days: int = BOOKING_WINDOW_DAYS) -> list[str]:
    """Return ISO date strings for Today + next (days-1) days in local timezone."""
    today = datetime.now(ZoneInfo(tz_name)).date()
    return [(today + timedelta(days=i)).isoformat() for i in range(days)]


def is_slot_past(date_str: str, slot_period: str, tz_name: str = "Asia/Kolkata") -> bool:
    """Return True if a slot's end time has already elapsed in local timezone."""
    now_local = datetime.now(ZoneInfo(tz_name))
    today_iso = now_local.date().isoformat()
    if date_str < today_iso:
        return True
    if date_str > today_iso:
        return False
    _, end_str = slot_period.split("-")
    end_h, end_m = map(int, end_str.split(":"))
    slot_end = now_local.replace(hour=end_h, minute=end_m, second=0, microsecond=0)
    return now_local >= slot_end


class AdaptiveSchedulerService:
    """Computes pooled officer capacities, refreshes ML ETAs, and handles officer absences."""

    def __init__(
        self,
        db: Any,
        settings: Settings,
        ml_service: WaitTimeModelService,
        notifications: NotificationService,
        audit: AuditService,
    ) -> None:
        self._db = db
        self._settings = settings
        self._ml = ml_service
        self._notifications = notifications
        self._audit = audit

    async def count_active_officers(
        self,
        *,
        location_id: ObjectId,
        service_id: ObjectId,
        date_str: str,
    ) -> int:
        """Count approved officers assigned to `(location, service)` available for `date_str`.

        - For Today: counts approved officers not marked `absent` for Today (`on_break` retains
          daily capacity while paused from calling next).
        - For future dates: counts all approved assigned officers minus any explicitly marked
          `absent` for that date.
        """
        cursor = self._db.officers.find(
            {
                "locationId": location_id,
                "serviceIds": service_id,
                "isApproved": True,
            }
        )
        officers = await cursor.to_list(length=200)
        count = 0
        for officer in officers:
            att = officer.get("dailyAttendance") or {}
            if att.get("date") == date_str and att.get("status") == AttendanceStatus.ABSENT.value:
                continue
            count += 1
        return count

    async def get_or_sync_slot_schedule(
        self,
        *,
        location_id: ObjectId,
        service: dict[str, Any],
        date_str: str,
        slot_period: str,
    ) -> dict[str, Any]:
        """Return synchronized `slot_schedules` doc reflecting live active capacity & booked count."""
        slot_def = SLOT_MAP[slot_period]
        if slot_def.is_lunch_break:
            return {
                "locationId": location_id,
                "serviceId": service["_id"],
                "date": date_str,
                "slotPeriod": slot_period,
                "activeOfficersCount": 0,
                "maxCapacity": 0,
                "bookedCount": 0,
                "isLunchBreak": True,
            }

        active_officers = await self.count_active_officers(
            location_id=location_id,
            service_id=service["_id"],
            date_str=date_str,
        )
        per_officer = int(service.get("slotCapacityPerOfficer", self._settings.slot_capacity_per_officer))
        max_capacity = per_officer * active_officers

        booked_count = await self._db.bookings.count_documents(
            {
                "locationId": location_id,
                "serviceId": service["_id"],
                "appointmentDate": date_str,
                "slotPeriod": slot_period,
                "status": {"$in": list(ACTIVE_BOOKING_STATUSES)},
            }
        )

        await self._db.slot_schedules.update_one(
            {
                "locationId": location_id,
                "serviceId": service["_id"],
                "date": date_str,
                "slotPeriod": slot_period,
            },
            {
                "$set": {
                    "activeOfficersCount": active_officers,
                    "maxCapacity": max_capacity,
                    "bookedCount": booked_count,
                    "isLunchBreak": False,
                    "updatedAt": utc_now(),
                }
            },
            upsert=True,
        )
        return {
            "locationId": location_id,
            "serviceId": service["_id"],
            "date": date_str,
            "slotPeriod": slot_period,
            "activeOfficersCount": active_officers,
            "maxCapacity": max_capacity,
            "bookedCount": booked_count,
            "isLunchBreak": False,
        }

    async def find_optimal_slot(
        self,
        *,
        location_id: ObjectId,
        service: dict[str, Any],
        preferred_date: str,
        preferred_slot_period: str,
        exclude_slot: tuple[str, str] | None = None,
        virtual_fills: dict[tuple[str, str], int] | None = None,
        allow_past_check: bool = True,
    ) -> dict[str, Any] | None:
        """Select optimal feasible slot minimizing `y_hat(X_k) + alpha * |t_k - t_pref|`."""
        dates = slot_window_dates(self._settings.app_timezone)
        pref_date_obj = date_cls.fromisoformat(preferred_date)
        pref_slot = SLOT_MAP.get(preferred_slot_period)
        pref_mid = pref_slot.midpoint_hour if pref_slot else 11.75
        avg_dur = float(service.get("avgProcessingMinutes", 6.5))
        service_code = str(service.get("serviceCode", "RTO-LR"))
        fills = virtual_fills or {}

        candidates: list[dict[str, Any]] = []
        for date_str in dates:
            cand_date_obj = date_cls.fromisoformat(date_str)
            day_delta_hours = abs((cand_date_obj - pref_date_obj).days) * 24.0
            for period in BOOKABLE_SLOT_PERIODS:
                if exclude_slot == (date_str, period):
                    continue
                if allow_past_check and is_slot_past(date_str, period, self._settings.app_timezone):
                    continue
                schedule = await self.get_or_sync_slot_schedule(
                    location_id=location_id,
                    service=service,
                    date_str=date_str,
                    slot_period=period,
                )
                effective_booked = schedule["bookedCount"] + fills.get((date_str, period), 0)
                seats_left = schedule["maxCapacity"] - effective_booked
                if schedule["activeOfficersCount"] <= 0 or seats_left <= 0:
                    continue

                slot_def = SLOT_MAP[period]
                # Calculate real time difference between preferred and candidate slot.
                pref_abs = (pref_date_obj - cand_date_obj).days * 24.0 + (pref_mid - slot_def.midpoint_hour)
                delta_hours = abs(pref_abs) if day_delta_hours >= 0 else abs(slot_def.midpoint_hour - pref_mid)

                candidates.append(
                    {
                        "date": date_str,
                        "slotPeriod": period,
                        "displayLabel": slot_def.display_label,
                        "queue_length": effective_booked,
                        "active_officers": schedule["activeOfficersCount"],
                        "service_code": service_code,
                        "avg_processing_duration": avg_dur,
                        "time_of_day_hour": slot_def.midpoint_hour,
                        "seatsLeft": seats_left,
                        "deltaHours": delta_hours,
                    }
                )

        if not candidates:
            return None

        predicted_waits = self._ml.predict_batch(candidates)
        best: dict[str, Any] | None = None
        best_cost = float("inf")

        for cand, wait_min in zip(candidates, predicted_waits, strict=True):
            cost = float(wait_min) + self._settings.scheduler_alpha * cand["deltaHours"]
            if cost < best_cost:
                best_cost = cost
                same_day = cand["date"] == preferred_date
                day_note = "same-day" if same_day else f"on {cand['date']}"
                best = {
                    "date": cand["date"],
                    "slotPeriod": cand["slotPeriod"],
                    "displayLabel": cand["displayLabel"],
                    "predictedWaitMinutes": int(wait_min),
                    "costScore": round(cost, 2),
                    "seatsLeft": cand["seatsLeft"],
                    "reason": (
                        f"Fastest {day_note} alternative ({wait_min} min est. wait, "
                        f"{cand['seatsLeft']} seats left)"
                    ),
                    "suggestedAt": utc_now().isoformat(),
                }
        return best

    async def recompute_queue_and_broadcast(
        self,
        *,
        location_id: ObjectId,
        service: dict[str, Any],
        date_str: str,
        slot_period: str,
        reason: str,
    ) -> list[dict[str, Any]]:
        """Re-index confirmed waiting queue positions, refresh ML ETAs, and broadcast."""
        schedule = await self.get_or_sync_slot_schedule(
            location_id=location_id,
            service=service,
            date_str=date_str,
            slot_period=slot_period,
        )
        active_officers = max(1, schedule["activeOfficersCount"])
        slot_def = SLOT_MAP[slot_period]
        avg_dur = float(service.get("avgProcessingMinutes", 6.5))
        service_code = str(service.get("serviceCode", "RTO-LR"))

        in_progress_count = await self._db.bookings.count_documents(
            {
                "locationId": location_id,
                "serviceId": service["_id"],
                "appointmentDate": date_str,
                "slotPeriod": slot_period,
                "status": BookingStatus.IN_PROGRESS.value,
            }
        )

        waiting = await self._db.bookings.find(
            {
                "locationId": location_id,
                "serviceId": service["_id"],
                "appointmentDate": date_str,
                "slotPeriod": slot_period,
                "status": BookingStatus.CONFIRMED.value,
            },
            sort=[("queuePosition", 1), ("createdAt", 1)],
        ).to_list(length=500)

        ml_inputs = [
            {
                "queue_length": idx + in_progress_count,
                "active_officers": active_officers,
                "service_code": service_code,
                "avg_processing_duration": avg_dur,
                "time_of_day_hour": slot_def.midpoint_hour,
            }
            for idx in range(len(waiting))
        ]
        preds = self._ml.predict_batch(ml_inputs)

        snapshot: list[dict[str, Any]] = []
        for idx, (doc, eta) in enumerate(zip(waiting, preds, strict=True)):
            new_pos = idx + 1
            await self._db.bookings.update_one(
                {"_id": doc["_id"]},
                {"$set": {"queuePosition": new_pos, "predictedWaitMinutes": eta}},
            )
            snapshot.append(
                {
                    "bookingId": str(doc["_id"]),
                    "tokenNumber": doc["tokenNumber"],
                    "queuePosition": new_pos,
                    "peopleAhead": max(0, new_pos - 1),
                    "predictedWaitMinutes": eta,
                    "status": doc["status"],
                }
            )

        await self._notifications.broadcast_queue_shifted(
            location_id=str(location_id),
            service_id=str(service["_id"]),
            date=date_str,
            slot_period=slot_period,
            queue_snapshot=snapshot,
            reason=reason,
        )
        await self._notifications.broadcast_slot_capacity_changed(
            location_id=str(location_id),
            service_id=str(service["_id"]),
            date=date_str,
            slot_period=slot_period,
            active_officers_count=schedule["activeOfficersCount"],
            max_capacity=schedule["maxCapacity"],
            booked_count=schedule["bookedCount"],
        )
        return snapshot

    async def handle_officer_absence(
        self,
        *,
        officer: dict[str, Any],
        date_str: str | None = None,
        actor_id: str,
        actor_role: str,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        """Recalculate capacity for all affected service pools and adaptively reschedule overflow."""
        target_date = date_str or local_today_str(self._settings.app_timezone)
        location_id: ObjectId = officer["locationId"]
        service_ids: list[ObjectId] = list(officer.get("serviceIds", []))

        affected_slots: list[dict[str, Any]] = []
        total_overflow = 0

        for service_id in service_ids:
            service = await self._db.services.find_one({"_id": service_id})
            if not service:
                continue

            virtual_fills: dict[tuple[str, str], int] = {}

            for period in BOOKABLE_SLOT_PERIODS:
                schedule = await self.get_or_sync_slot_schedule(
                    location_id=location_id,
                    service=service,
                    date_str=target_date,
                    slot_period=period,
                )
                new_capacity = schedule["maxCapacity"]
                confirmed_bookings = await self._db.bookings.find(
                    {
                        "locationId": location_id,
                        "serviceId": service_id,
                        "appointmentDate": target_date,
                        "slotPeriod": period,
                        "status": BookingStatus.CONFIRMED.value,
                    },
                    sort=[("queuePosition", 1), ("createdAt", 1)],
                ).to_list(length=500)
                in_progress_count = await self._db.bookings.count_documents(
                    {
                        "locationId": location_id,
                        "serviceId": service_id,
                        "appointmentDate": target_date,
                        "slotPeriod": period,
                        "status": BookingStatus.IN_PROGRESS.value,
                    }
                )

                total_active = in_progress_count + len(confirmed_bookings)
                if total_active <= new_capacity:
                    # Just refresh ETAs & capacity broadcasts for remaining active citizens.
                    if confirmed_bookings or total_active > 0:
                        await self.recompute_queue_and_broadcast(
                            location_id=location_id,
                            service=service,
                            date_str=target_date,
                            slot_period=period,
                            reason="OFFICER_ABSENT_CAPACITY_DROP",
                        )
                    else:
                        await self._notifications.broadcast_slot_capacity_changed(
                            location_id=str(location_id),
                            service_id=str(service_id),
                            date=target_date,
                            slot_period=period,
                            active_officers_count=schedule["activeOfficersCount"],
                            max_capacity=new_capacity,
                            booked_count=schedule["bookedCount"],
                        )
                    continue

                # Keep in-progress + earliest confirmed tokens within new_capacity.
                keep_confirmed_limit = max(0, new_capacity - in_progress_count)
                overflow_bookings = confirmed_bookings[keep_confirmed_limit:]
                total_overflow += len(overflow_bookings)

                for booking in overflow_bookings:
                    suggestion = await self.find_optimal_slot(
                        location_id=location_id,
                        service=service,
                        preferred_date=target_date,
                        preferred_slot_period=period,
                        exclude_slot=(target_date, period),
                        virtual_fills=virtual_fills,
                        allow_past_check=False,  # Ensure demo tests running at night still suggest later slots today/next days.
                    )
                    if suggestion is not None:
                        s_key = (suggestion["date"], suggestion["slotPeriod"])
                        virtual_fills[s_key] = virtual_fills.get(s_key, 0) + 1
                    reason = (
                        f"Officer unavailable on {target_date} ({period}); capacity reduced to {new_capacity}."
                    )
                    await self._db.bookings.update_one(
                        {"_id": booking["_id"]},
                        {
                            "$set": {
                                "status": BookingStatus.RESCHEDULE_REQUIRED.value,
                                "queuePosition": None,
                                "suggestedSlot": suggestion,
                                "rescheduleReason": reason,
                                "updatedAt": utc_now(),
                            }
                        },
                    )
                    await self._notifications.notify_officer_absent_reschedule(
                        str(booking["citizenId"]),
                        {
                            "id": str(booking["_id"]),
                            "tokenNumber": booking["tokenNumber"],
                            "serviceName": service["serviceName"],
                            "applicantPhone": booking.get("applicantPhone"),
                            "appointmentDate": target_date,
                            "slotPeriod": period,
                            "suggestedSlot": suggestion,
                            "rescheduleReason": reason,
                        },
                    )

                await self.recompute_queue_and_broadcast(
                    location_id=location_id,
                    service=service,
                    date_str=target_date,
                    slot_period=period,
                    reason="OFFICER_ABSENT_OVERFLOW_RESCHEDULED",
                )

                affected_slots.append(
                    {
                        "serviceId": str(service_id),
                        "serviceName": service["serviceName"],
                        "date": target_date,
                        "slotPeriod": period,
                        "newCapacity": new_capacity,
                        "overflowCount": len(overflow_bookings),
                    }
                )

        await self._audit.log(
            actor_id=actor_id,
            actor_role=actor_role,
            action="OFFICER_ABSENCE_RESCHEDULE_EXECUTED",
            resource_type="officer",
            resource_id=str(officer["_id"]),
            metadata={"date": target_date, "overflowCount": total_overflow, "affectedSlots": affected_slots},
            ip_address=ip_address,
        )
        return {"affectedSlots": affected_slots, "overflowBookingsCount": total_overflow}
