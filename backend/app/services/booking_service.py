"""Booking creation (under priority batch lock), non-degrading queue, cancel & reschedule."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument

from app.core.config import Settings
from app.core.constants import (
    ACTIVE_BOOKING_STATUSES,
    BookingStatus,
    SERVICE_FORM_FIELDS,
    SLOT_MAP,
    compute_priority_tier,
)
from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    NotFoundError,
    SlotFullError,
    ValidationFailureError,
)
from app.core.metrics import metrics
from app.core.security import normalize_indian_phone, utc_now
from app.ml.model_service import WaitTimeModelService
from app.schemas.booking import CreateBookingRequest, RescheduleBookingRequest
from app.schemas.common import to_object_id
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService
from app.services.otp_service import ensure_utc
from app.services.priority_queue import PriorityBookingCoordinator
from app.services.scheduler_service import AdaptiveSchedulerService, is_slot_past, slot_window_dates


class BookingService:
    """Orchestrates pooled slot bookings, token allocation, reschedules, and cancellations."""

    def __init__(
        self,
        db: Any,
        settings: Settings,
        ml_service: WaitTimeModelService,
        scheduler: AdaptiveSchedulerService,
        priority_lock: PriorityBookingCoordinator,
        notifications: NotificationService,
        audit: AuditService,
    ) -> None:
        self._db = db
        self._settings = settings
        self._ml = ml_service
        self._scheduler = scheduler
        self._priority_lock = priority_lock
        self._notifications = notifications
        self._audit = audit

    async def serialize_booking(self, doc: dict[str, Any]) -> dict[str, Any]:
        """Hydrate booking document with live display labels and counter assignment."""
        svc = await self._db.services.find_one({"_id": doc["serviceId"]})
        loc = await self._db.locations.find_one({"_id": doc["locationId"]})
        counter_num = None
        if doc.get("assignedOfficerId"):
            off = await self._db.officers.find_one({"_id": doc["assignedOfficerId"]})
            if off:
                counter_num = off.get("counterNumber")

        slot_def = SLOT_MAP.get(doc["slotPeriod"])
        called_dt = ensure_utc(doc.get("calledAt"))
        completed_dt = ensure_utc(doc.get("completedAt"))
        created_dt = ensure_utc(doc.get("createdAt"))
        grace_ends = (
            (called_dt + timedelta(seconds=self._settings.no_show_grace_seconds)).isoformat()
            if called_dt and doc.get("status") == BookingStatus.IN_PROGRESS.value
            else None
        )

        q_pos = doc.get("queuePosition")
        people_ahead = max(0, int(q_pos) - 1) if q_pos is not None and doc.get("status") == BookingStatus.CONFIRMED.value else 0

        return {
            "id": str(doc["_id"]),
            "tokenNumber": doc["tokenNumber"],
            "citizenId": str(doc["citizenId"]),
            "applicantName": doc.get("applicantName", ""),
            "applicantPhone": doc.get("applicantPhone", ""),
            "applicantAge": doc.get("applicantAge"),
            "applicantIsDisabled": bool(doc.get("applicantIsDisabled", False)),
            "serviceId": str(doc["serviceId"]),
            "serviceName": svc["serviceName"] if svc else doc.get("serviceName", ""),
            "serviceCode": svc["serviceCode"] if svc else doc.get("serviceCode", ""),
            "departmentName": svc.get("departmentName", "") if svc else doc.get("departmentName", ""),
            "locationId": str(doc["locationId"]),
            "locationName": loc["name"] if loc else "",
            "assignedOfficerId": str(doc["assignedOfficerId"]) if doc.get("assignedOfficerId") else None,
            "assignedCounterNumber": counter_num,
            "appointmentDate": doc["appointmentDate"],
            "slotPeriod": doc["slotPeriod"],
            "slotDisplayLabel": slot_def.display_label if slot_def else doc["slotPeriod"],
            "queuePosition": int(q_pos) if q_pos is not None else None,
            "peopleAhead": people_ahead,
            "priorityTier": int(doc["priorityTier"]),
            "priorityReason": doc.get("priorityReason", "standard"),
            "serviceFormData": doc.get("serviceFormData", {}),
            "status": doc["status"],
            "predictedWaitMinutes": int(doc.get("predictedWaitMinutes", 0)),
            "actualWaitMinutes": doc.get("actualWaitMinutes"),
            "suggestedSlot": doc.get("suggestedSlot"),
            "rescheduleReason": doc.get("rescheduleReason"),
            "calledAt": called_dt.isoformat() if called_dt else None,
            "completedAt": completed_dt.isoformat() if completed_dt else None,
            "graceEndsAt": grace_ends,
            "createdAt": created_dt.isoformat() if created_dt else utc_now().isoformat(),
        }

    async def _next_token_number(self, *, location_id: ObjectId, dept_code: str, date_str: str) -> str:
        """Atomically increment per-location/department/date token sequence (e.g., `RTO025`)."""
        counter_id = f"{location_id}:{dept_code}:{date_str}"
        counter = await self._db.counters.find_one_and_update(
            {"_id": counter_id},
            {"$inc": {"seq": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        seq = int(counter["seq"]) if counter else 1
        return f"{dept_code}{seq:03d}"

    def _validate_service_form(self, service_code: str, form_data: dict[str, Any]) -> dict[str, Any]:
        """Validate required service-specific form fields and sanitize strings."""
        fields = SERVICE_FORM_FIELDS.get(service_code, [])
        cleaned: dict[str, Any] = {}
        for field_def in fields:
            key = field_def["name"]
            val = form_data.get(key)
            if isinstance(val, str):
                val = val.strip()
            if field_def.get("required") and (val is None or val == ""):
                raise ValidationFailureError(f"'{field_def['label']}' is required for this service.")
            if val is not None and val != "":
                cleaned[key] = str(val)[:120]
        # Preserve any extra non-empty safe keys if present.
        for key, val in form_data.items():
            if key not in cleaned and isinstance(val, (str, int, float, bool)):
                cleaned[str(key)[:40]] = str(val)[:120] if isinstance(val, str) else val
        return cleaned

    def _validate_slot_selection(self, date_str: str, slot_period: str, *, allow_past: bool = False) -> None:
        valid_dates = slot_window_dates(self._settings.app_timezone)
        if date_str not in valid_dates:
            raise ValidationFailureError("Appointments can only be booked within the 4-day window (Today + next 3 days).")
        slot_def = SLOT_MAP.get(slot_period)
        if slot_def is None:
            raise ValidationFailureError("Invalid time slot period.")
        if slot_def.is_lunch_break:
            raise ValidationFailureError("The 12:30–01:30 PM window is reserved for Lunch Break.")
        if not allow_past and is_slot_past(date_str, slot_period, self._settings.app_timezone):
            raise ValidationFailureError("This time slot has already ended. Please choose an upcoming slot.")

    async def create_booking(
        self,
        *,
        citizen_id: str,
        payload: CreateBookingRequest,
        ip_address: str | None = None,
        request_ts: datetime | None = None,
        allow_past_for_test: bool = False,
    ) -> dict[str, Any]:
        """Create a pooled booking under the per-slot race-condition priority batch lock."""
        citizen_oid = to_object_id(citizen_id)
        svc_oid = to_object_id(payload.serviceId)
        loc_oid = to_object_id(payload.locationId)
        if not (citizen_oid and svc_oid and loc_oid):
            raise ValidationFailureError("Invalid service, location, or citizen identifier.")

        self._validate_slot_selection(
            payload.appointmentDate,
            payload.slotPeriod,
            allow_past=allow_past_for_test,
        )

        citizen = await self._db.users.find_one({"_id": citizen_oid})
        if not citizen:
            raise NotFoundError("Citizen profile not found.")
        svc = await self._db.services.find_one({"_id": svc_oid, "locationId": loc_oid})
        if not svc:
            raise NotFoundError("Service not found at the selected location.")

        dept = await self._db.departments.find_one({"_id": svc["departmentId"]})
        dept_code = dept["code"] if dept else svc["serviceCode"].split("-")[0]

        applicant_phone = normalize_indian_phone(payload.applicantPhone)
        applicant_age = payload.applicantAge if payload.applicantAge is not None else citizen.get("age")
        applicant_disabled = bool(payload.applicantIsDisabled)
        priority_tier, priority_reason = compute_priority_tier(applicant_age, applicant_disabled)
        cleaned_form = self._validate_service_form(svc["serviceCode"], payload.serviceFormData)

        # Optional "Update Profile" checkbox from the booking modal.
        if payload.updateProfile:
            await self._db.users.update_one(
                {"_id": citizen_oid},
                {
                    "$set": {
                        "name": payload.applicantName.strip(),
                        "age": applicant_age,
                        "isDisabled": applicant_disabled,
                        "updatedAt": utc_now(),
                    }
                },
            )

        slot_key = f"{loc_oid}:{svc_oid}:{payload.appointmentDate}:{payload.slotPeriod}"

        async def _commit_reservation() -> dict[str, Any]:
            schedule = await self._scheduler.get_or_sync_slot_schedule(
                location_id=loc_oid,
                service=svc,
                date_str=payload.appointmentDate,
                slot_period=payload.slotPeriod,
            )
            max_cap = int(schedule["maxCapacity"])
            if schedule["activeOfficersCount"] <= 0 or max_cap <= 0:
                raise SlotFullError("No active officers are currently available for this slot.")

            # Conditional atomic reservation guard against overbooking (works on standalone MongoDB & replica sets).
            reserved = await self._db.slot_schedules.find_one_and_update(
                {
                    "locationId": loc_oid,
                    "serviceId": svc_oid,
                    "date": payload.appointmentDate,
                    "slotPeriod": payload.slotPeriod,
                    "bookedCount": {"$lt": max_cap},
                },
                {"$inc": {"bookedCount": 1}, "$set": {"updatedAt": utc_now()}},
                return_document=ReturnDocument.AFTER,
            )
            if reserved is None:
                metrics.inc("booking_slot_full_rejections_total")
                raise SlotFullError("This slot is full. Please choose another available time window.")

            # Non-degrading invariant: strictly append behind all existing confirmed bookings.
            last_confirmed = await self._db.bookings.find_one(
                {
                    "locationId": loc_oid,
                    "serviceId": svc_oid,
                    "appointmentDate": payload.appointmentDate,
                    "slotPeriod": payload.slotPeriod,
                    "status": BookingStatus.CONFIRMED.value,
                },
                sort=[("queuePosition", -1)],
            )
            in_progress_count = await self._db.bookings.count_documents(
                {
                    "locationId": loc_oid,
                    "serviceId": svc_oid,
                    "appointmentDate": payload.appointmentDate,
                    "slotPeriod": payload.slotPeriod,
                    "status": BookingStatus.IN_PROGRESS.value,
                }
            )
            queue_position = int(last_confirmed["queuePosition"]) + 1 if last_confirmed and last_confirmed.get("queuePosition") else 1
            slot_def = SLOT_MAP[payload.slotPeriod]
            eta = self._ml.predict_wait_minutes(
                queue_length=(queue_position - 1) + in_progress_count,
                active_officers=max(1, schedule["activeOfficersCount"]),
                service_code=svc["serviceCode"],
                avg_processing_duration=float(svc.get("avgProcessingMinutes", 6.5)),
                time_of_day_hour=slot_def.midpoint_hour,
            )
            token_number = await self._next_token_number(
                location_id=loc_oid,
                dept_code=dept_code,
                date_str=payload.appointmentDate,
            )
            now = utc_now()
            booking_doc = {
                "tokenNumber": token_number,
                "citizenId": citizen_oid,
                "applicantName": payload.applicantName.strip(),
                "applicantPhone": applicant_phone,
                "applicantAge": applicant_age,
                "applicantIsDisabled": applicant_disabled,
                "serviceId": svc_oid,
                "serviceName": svc["serviceName"],
                "serviceCode": svc["serviceCode"],
                "departmentName": svc.get("departmentName", ""),
                "locationId": loc_oid,
                "assignedOfficerId": None,
                "appointmentDate": payload.appointmentDate,
                "slotPeriod": payload.slotPeriod,
                "queuePosition": queue_position,
                "priorityTier": priority_tier,
                "priorityReason": priority_reason,
                "serviceFormData": cleaned_form,
                "status": BookingStatus.CONFIRMED.value,
                "predictedWaitMinutes": eta,
                "actualWaitMinutes": None,
                "suggestedSlot": None,
                "rescheduleReason": None,
                "calledAt": None,
                "completedAt": None,
                "createdAt": now,
                "updatedAt": now,
            }
            ins = await self._db.bookings.insert_one(booking_doc)
            booking_doc["_id"] = ins.inserted_id
            return booking_doc

        booking_doc = await self._priority_lock.execute(
            slot_key=slot_key,
            priority_tier=priority_tier,
            request_ts=request_ts,
            handler=_commit_reservation,
        )

        serialized = await self.serialize_booking(booking_doc)
        metrics.inc("bookings_created_total")

        # Notify citizen and broadcast updated capacity to slot subscribers.
        sched_after = await self._scheduler.get_or_sync_slot_schedule(
            location_id=loc_oid,
            service=svc,
            date_str=payload.appointmentDate,
            slot_period=payload.slotPeriod,
        )
        await self._notifications.notify_booking_confirmed(citizen_id, serialized)
        await self._notifications.broadcast_slot_capacity_changed(
            location_id=str(loc_oid),
            service_id=str(svc_oid),
            date=payload.appointmentDate,
            slot_period=payload.slotPeriod,
            active_officers_count=sched_after["activeOfficersCount"],
            max_capacity=sched_after["maxCapacity"],
            booked_count=sched_after["bookedCount"],
        )
        await self._audit.log(
            actor_id=citizen_id,
            actor_role="citizen",
            action="BOOKING_CREATED",
            resource_type="booking",
            resource_id=serialized["id"],
            metadata={
                "tokenNumber": serialized["tokenNumber"],
                "slot": f"{payload.appointmentDate} {payload.slotPeriod}",
                "priorityTier": priority_tier,
                "queuePosition": serialized["queuePosition"],
            },
            ip_address=ip_address,
        )
        return serialized

    async def list_my_bookings(self, citizen_id: str) -> list[dict[str, Any]]:
        oid = to_object_id(citizen_id)
        if oid is None:
            raise NotFoundError("Citizen not found.")
        docs = await self._db.bookings.find(
            {"citizenId": oid},
            sort=[("createdAt", -1)],
        ).to_list(length=100)
        return [await self.serialize_booking(doc) for doc in docs]

    async def get_booking_for_citizen(self, citizen_id: str, booking_id: str) -> dict[str, Any]:
        b_oid = to_object_id(booking_id)
        if b_oid is None:
            raise ValidationFailureError("Invalid booking ID.")
        doc = await self._db.bookings.find_one({"_id": b_oid})
        if not doc:
            raise NotFoundError("Booking not found.")
        if str(doc["citizenId"]) != citizen_id:
            raise AuthorizationError("You do not have access to this booking.")
        return await self.serialize_booking(doc)

    async def get_suggestions_for_booking(self, citizen_id: str, booking_id: str) -> dict[str, Any]:
        b_oid = to_object_id(booking_id)
        if b_oid is None:
            raise ValidationFailureError("Invalid booking ID.")
        doc = await self._db.bookings.find_one({"_id": b_oid})
        if not doc:
            raise NotFoundError("Booking not found.")
        if str(doc["citizenId"]) != citizen_id:
            raise AuthorizationError("You do not have access to this booking.")
        svc = await self._db.services.find_one({"_id": doc["serviceId"]})
        if not svc:
            raise NotFoundError("Service not found.")

        optimal = await self._scheduler.find_optimal_slot(
            location_id=doc["locationId"],
            service=svc,
            preferred_date=doc["appointmentDate"],
            preferred_slot_period=doc["slotPeriod"],
            exclude_slot=(doc["appointmentDate"], doc["slotPeriod"]),
            allow_past_check=False,
        )
        return {"bookingId": booking_id, "suggestedSlot": optimal}

    async def reschedule_booking(
        self,
        *,
        citizen_id: str,
        booking_id: str,
        payload: RescheduleBookingRequest,
        ip_address: str | None = None,
        allow_past_for_test: bool = False,
    ) -> dict[str, Any]:
        b_oid = to_object_id(booking_id)
        if b_oid is None:
            raise ValidationFailureError("Invalid booking ID.")
        doc = await self._db.bookings.find_one({"_id": b_oid})
        if not doc:
            raise NotFoundError("Booking not found.")
        if str(doc["citizenId"]) != citizen_id:
            raise AuthorizationError("You can only reschedule your own bookings.")

        if doc["status"] not in (BookingStatus.CONFIRMED.value, BookingStatus.RESCHEDULE_REQUIRED.value):
            raise ConflictError(f"Bookings with status '{doc['status']}' cannot be rescheduled.")

        if payload.acceptSuggested:
            suggested = doc.get("suggestedSlot")
            if not suggested:
                raise ValidationFailureError("No suggested slot is attached to this booking.")
            target_date = suggested["date"]
            target_period = suggested["slotPeriod"]
        else:
            if not payload.appointmentDate or not payload.slotPeriod:
                raise ValidationFailureError("Provide appointmentDate and slotPeriod, or set acceptSuggested=true.")
            target_date = payload.appointmentDate
            target_period = payload.slotPeriod

        if target_date == doc["appointmentDate"] and target_period == doc["slotPeriod"]:
            raise ValidationFailureError("Booking is already scheduled in that slot.")

        self._validate_slot_selection(target_date, target_period, allow_past=allow_past_for_test or payload.acceptSuggested)

        svc = await self._db.services.find_one({"_id": doc["serviceId"]})
        if not svc:
            raise NotFoundError("Service not found.")

        old_date = doc["appointmentDate"]
        old_period = doc["slotPeriod"]
        old_held_seat = doc["status"] == BookingStatus.CONFIRMED.value
        loc_oid: ObjectId = doc["locationId"]
        svc_oid: ObjectId = doc["serviceId"]
        target_key = f"{loc_oid}:{svc_oid}:{target_date}:{target_period}"

        async def _commit_move() -> dict[str, Any]:
            schedule = await self._scheduler.get_or_sync_slot_schedule(
                location_id=loc_oid,
                service=svc,
                date_str=target_date,
                slot_period=target_period,
            )
            max_cap = int(schedule["maxCapacity"])
            if schedule["activeOfficersCount"] <= 0 or max_cap <= 0:
                raise SlotFullError("No active officers are available in the selected target slot.")

            reserved = await self._db.slot_schedules.find_one_and_update(
                {
                    "locationId": loc_oid,
                    "serviceId": svc_oid,
                    "date": target_date,
                    "slotPeriod": target_period,
                    "bookedCount": {"$lt": max_cap},
                },
                {"$inc": {"bookedCount": 1}, "$set": {"updatedAt": utc_now()}},
                return_document=ReturnDocument.AFTER,
            )
            if reserved is None:
                raise SlotFullError("Selected target slot is full. Please pick another slot.")

            last_confirmed = await self._db.bookings.find_one(
                {
                    "locationId": loc_oid,
                    "serviceId": svc_oid,
                    "appointmentDate": target_date,
                    "slotPeriod": target_period,
                    "status": BookingStatus.CONFIRMED.value,
                },
                sort=[("queuePosition", -1)],
            )
            in_prog = await self._db.bookings.count_documents(
                {
                    "locationId": loc_oid,
                    "serviceId": svc_oid,
                    "appointmentDate": target_date,
                    "slotPeriod": target_period,
                    "status": BookingStatus.IN_PROGRESS.value,
                }
            )
            new_pos = int(last_confirmed["queuePosition"]) + 1 if last_confirmed and last_confirmed.get("queuePosition") else 1
            slot_def = SLOT_MAP[target_period]
            new_eta = self._ml.predict_wait_minutes(
                queue_length=(new_pos - 1) + in_prog,
                active_officers=max(1, schedule["activeOfficersCount"]),
                service_code=svc["serviceCode"],
                avg_processing_duration=float(svc.get("avgProcessingMinutes", 6.5)),
                time_of_day_hour=slot_def.midpoint_hour,
            )

            await self._db.bookings.update_one(
                {"_id": b_oid},
                {
                    "$set": {
                        "appointmentDate": target_date,
                        "slotPeriod": target_period,
                        "queuePosition": new_pos,
                        "status": BookingStatus.CONFIRMED.value,
                        "predictedWaitMinutes": new_eta,
                        "suggestedSlot": None,
                        "rescheduleReason": None,
                        "updatedAt": utc_now(),
                    }
                },
            )
            return await self._db.bookings.find_one({"_id": b_oid})

        updated_doc = await self._priority_lock.execute(
            slot_key=target_key,
            priority_tier=int(doc["priorityTier"]),
            handler=_commit_move,
        )

        # Release old slot & shift remaining citizens forward if old booking occupied a seat.
        if old_held_seat:
            await self._scheduler.recompute_queue_and_broadcast(
                location_id=loc_oid,
                service=svc,
                date_str=old_date,
                slot_period=old_period,
                reason="BOOKING_RESCHEDULED_OUT",
            )
        await self._scheduler.recompute_queue_and_broadcast(
            location_id=loc_oid,
            service=svc,
            date_str=target_date,
            slot_period=target_period,
            reason="BOOKING_RESCHEDULED_IN",
        )

        serialized = await self.serialize_booking(updated_doc)
        metrics.inc("bookings_rescheduled_total")
        await self._audit.log(
            actor_id=citizen_id,
            actor_role="citizen",
            action="BOOKING_RESCHEDULED",
            resource_type="booking",
            resource_id=booking_id,
            metadata={
                "from": f"{old_date} {old_period}",
                "to": f"{target_date} {target_period}",
                "acceptedSuggested": payload.acceptSuggested,
            },
            ip_address=ip_address,
        )
        return serialized

    async def cancel_booking(
        self,
        *,
        citizen_id: str,
        booking_id: str,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        b_oid = to_object_id(booking_id)
        if b_oid is None:
            raise ValidationFailureError("Invalid booking ID.")
        doc = await self._db.bookings.find_one({"_id": b_oid})
        if not doc:
            raise NotFoundError("Booking not found.")
        if str(doc["citizenId"]) != citizen_id:
            raise AuthorizationError("You can only cancel your own bookings.")
        if doc["status"] not in (BookingStatus.CONFIRMED.value, BookingStatus.RESCHEDULE_REQUIRED.value):
            raise ConflictError(f"Bookings with status '{doc['status']}' cannot be cancelled.")

        was_confirmed = doc["status"] == BookingStatus.CONFIRMED.value
        await self._db.bookings.update_one(
            {"_id": b_oid},
            {
                "$set": {
                    "status": BookingStatus.CANCELLED.value,
                    "queuePosition": None,
                    "suggestedSlot": None,
                    "updatedAt": utc_now(),
                }
            },
        )

        svc = await self._db.services.find_one({"_id": doc["serviceId"]})
        if was_confirmed and svc:
            await self._scheduler.recompute_queue_and_broadcast(
                location_id=doc["locationId"],
                service=svc,
                date_str=doc["appointmentDate"],
                slot_period=doc["slotPeriod"],
                reason="BOOKING_CANCELLED",
            )

        updated = await self._db.bookings.find_one({"_id": b_oid})
        serialized = await self.serialize_booking(updated)
        metrics.inc("bookings_cancelled_total")
        await self._audit.log(
            actor_id=citizen_id,
            actor_role="citizen",
            action="BOOKING_CANCELLED",
            resource_type="booking",
            resource_id=booking_id,
            metadata={"tokenNumber": serialized["tokenNumber"]},
            ip_address=ip_address,
        )
        return serialized
