"""Catalog service serving locations, departments, services, and 4-day slot grids."""

from __future__ import annotations

from datetime import date as date_cls
from typing import Any

from bson import ObjectId

from app.core.config import Settings
from app.core.constants import (
    ACTIVE_BOOKING_STATUSES,
    SERVICE_FORM_FIELDS,
    SLOT_DEFINITIONS,
)
from app.core.exceptions import NotFoundError, ValidationFailureError
from app.core.security import local_today_str
from app.ml.model_service import WaitTimeModelService
from app.schemas.common import to_object_id
from app.services.scheduler_service import AdaptiveSchedulerService, is_slot_past, slot_window_dates


def _load_level(booked: int, max_cap: int, is_lunch: bool, is_past: bool) -> str:
    if is_lunch:
        return "lunch"
    if is_past:
        return "past"
    if max_cap <= 0 or booked >= max_cap:
        return "full"
    ratio = booked / max_cap
    if ratio < 0.45:
        return "low"
    if ratio < 0.8:
        return "moderate"
    return "high"


class CatalogService:
    """Queries government departments, pooled services, and live ML-enriched slot availability."""

    def __init__(
        self,
        db: Any,
        settings: Settings,
        ml_service: WaitTimeModelService,
        scheduler: AdaptiveSchedulerService,
    ) -> None:
        self._db = db
        self._settings = settings
        self._ml = ml_service
        self._scheduler = scheduler

    async def list_locations(self) -> list[dict[str, Any]]:
        docs = await self._db.locations.find({}, sort=[("name", 1)]).to_list(length=50)
        return [
            {
                "id": str(doc["_id"]),
                "code": doc["code"],
                "name": doc["name"],
                "district": doc.get("district", doc["name"]),
                "state": doc.get("state", "Andhra Pradesh"),
            }
            for doc in docs
        ]

    async def list_departments(self, location_id: str | None = None) -> list[dict[str, Any]]:
        loc_oid: ObjectId | None = None
        if location_id:
            loc_oid = to_object_id(location_id)
            if loc_oid is None:
                raise ValidationFailureError("Invalid locationId format.")

        depts = await self._db.departments.find({}, sort=[("order", 1), ("name", 1)]).to_list(length=50)
        today = local_today_str(self._settings.app_timezone)
        results: list[dict[str, Any]] = []

        for dept in depts:
            svc_query: dict[str, Any] = {"departmentId": dept["_id"], "isActive": {"$ne": False}}
            if loc_oid is not None:
                svc_query["locationId"] = loc_oid
            services = await self._db.services.find(svc_query).to_list(length=100)

            officer_query: dict[str, Any] = {"departmentId": dept["_id"], "isApproved": True}
            if loc_oid is not None:
                officer_query["locationId"] = loc_oid
            officers = await self._db.officers.find(officer_query).to_list(length=200)
            active_officers = sum(
                1
                for off in officers
                if not (
                    (off.get("dailyAttendance") or {}).get("date") == today
                    and (off.get("dailyAttendance") or {}).get("status") == "absent"
                )
            )

            # Deduplicate unique service names when showing across all locations.
            unique_names = {s["serviceName"] for s in services}

            ml_inputs = []
            for svc in services:
                q_len = await self._db.bookings.count_documents(
                    {
                        "locationId": svc["locationId"],
                        "serviceId": svc["_id"],
                        "appointmentDate": today,
                        "status": {"$in": list(ACTIVE_BOOKING_STATUSES)},
                    }
                )
                ml_inputs.append(
                    {
                        "queue_length": max(0, q_len // max(1, len(SLOT_DEFINITIONS) - 1)),
                        "active_officers": max(1, active_officers),
                        "service_code": svc["serviceCode"],
                        "avg_processing_duration": float(svc.get("avgProcessingMinutes", 6.5)),
                        "time_of_day_hour": 11.75,
                    }
                )
            waits = self._ml.predict_batch(ml_inputs)
            avg_wait = int(round(sum(waits) / len(waits))) if waits else 0

            results.append(
                {
                    "id": str(dept["_id"]),
                    "code": dept["code"],
                    "name": dept["name"],
                    "description": dept.get("description", ""),
                    "icon": dept.get("icon", "Building2"),
                    "serviceCount": len(unique_names) if loc_oid is None else len(services),
                    "activeOfficersCount": active_officers,
                    "avgPredictedWaitMinutes": avg_wait,
                }
            )
        return results

    async def list_department_services(self, dept_id: str, location_id: str | None = None) -> list[dict[str, Any]]:
        dept_oid = to_object_id(dept_id)
        if dept_oid is None:
            raise ValidationFailureError("Invalid department id.")
        dept = await self._db.departments.find_one({"_id": dept_oid})
        if not dept:
            raise NotFoundError("Department not found.")

        query: dict[str, Any] = {"departmentId": dept_oid, "isActive": {"$ne": False}}
        if location_id:
            loc_oid = to_object_id(location_id)
            if loc_oid is None:
                raise ValidationFailureError("Invalid locationId.")
            query["locationId"] = loc_oid
        else:
            # Default to primary location (Kakinada) if multiple locations exist and caller didn't filter.
            default_loc = await self._db.locations.find_one({}, sort=[("isPrimary", -1), ("name", 1)])
            if default_loc:
                query["locationId"] = default_loc["_id"]

        services = await self._db.services.find(query, sort=[("serviceName", 1)]).to_list(length=100)
        return [await self._serialize_service(svc, dept) for svc in services]

    async def get_service(self, service_id: str) -> dict[str, Any]:
        svc_oid = to_object_id(service_id)
        if svc_oid is None:
            raise ValidationFailureError("Invalid service id.")
        svc = await self._db.services.find_one({"_id": svc_oid})
        if not svc:
            raise NotFoundError("Service not found.")
        dept = await self._db.departments.find_one({"_id": svc["departmentId"]})
        return await self._serialize_service(svc, dept or {"name": svc.get("departmentName", ""), "code": ""})

    async def get_service_slots(self, service_id: str) -> dict[str, Any]:
        svc_oid = to_object_id(service_id)
        if svc_oid is None:
            raise ValidationFailureError("Invalid service id.")
        svc = await self._db.services.find_one({"_id": svc_oid})
        if not svc:
            raise NotFoundError("Service not found.")

        loc = await self._db.locations.find_one({"_id": svc["locationId"]})
        today_str = local_today_str(self._settings.app_timezone)
        dates = slot_window_dates(self._settings.app_timezone)
        today_active_officers = await self._scheduler.count_active_officers(
            location_id=svc["locationId"],
            service_id=svc["_id"],
            date_str=today_str,
        )

        days_payload: list[dict[str, Any]] = []
        for date_str in dates:
            d_obj = date_cls.fromisoformat(date_str)
            is_today = date_str == today_str
            day_label = "Today" if is_today else d_obj.strftime("%a, %d %b")

            slots_payload: list[dict[str, Any]] = []
            batch_inputs: list[dict[str, Any]] = []
            raw_slots: list[dict[str, Any]] = []

            for slot_def in SLOT_DEFINITIONS:
                past = is_slot_past(date_str, slot_def.period, self._settings.app_timezone)
                if slot_def.is_lunch_break:
                    raw_slots.append(
                        {
                            "slot_def": slot_def,
                            "past": past,
                            "schedule": {
                                "activeOfficersCount": 0,
                                "maxCapacity": 0,
                                "bookedCount": 0,
                                "isLunchBreak": True,
                            },
                        }
                    )
                    batch_inputs.append(
                        {
                            "queue_length": 0,
                            "active_officers": 1,
                            "service_code": svc["serviceCode"],
                            "avg_processing_duration": float(svc.get("avgProcessingMinutes", 6.5)),
                            "time_of_day_hour": slot_def.midpoint_hour,
                        }
                    )
                    continue

                sched = await self._scheduler.get_or_sync_slot_schedule(
                    location_id=svc["locationId"],
                    service=svc,
                    date_str=date_str,
                    slot_period=slot_def.period,
                )
                raw_slots.append({"slot_def": slot_def, "past": past, "schedule": sched})
                batch_inputs.append(
                    {
                        "queue_length": sched["bookedCount"],
                        "active_officers": max(1, sched["activeOfficersCount"]),
                        "service_code": svc["serviceCode"],
                        "avg_processing_duration": float(svc.get("avgProcessingMinutes", 6.5)),
                        "time_of_day_hour": slot_def.midpoint_hour,
                    }
                )

            preds = self._ml.predict_batch(batch_inputs)
            for item, eta in zip(raw_slots, preds, strict=True):
                slot_def = item["slot_def"]
                sched = item["schedule"]
                booked = int(sched["bookedCount"])
                max_cap = int(sched["maxCapacity"])
                seats_left = max(0, max_cap - booked)
                slots_payload.append(
                    {
                        "slotPeriod": slot_def.period,
                        "displayLabel": slot_def.display_label,
                        "isLunchBreak": slot_def.is_lunch_break,
                        "isPast": item["past"],
                        "activeOfficersCount": int(sched["activeOfficersCount"]),
                        "maxCapacity": max_cap,
                        "bookedCount": booked,
                        "seatsLeft": seats_left,
                        "predictedWaitMinutes": 0 if slot_def.is_lunch_break else int(eta),
                        "loadLevel": _load_level(booked, max_cap, slot_def.is_lunch_break, item["past"]),
                    }
                )

            days_payload.append(
                {
                    "date": date_str,
                    "dayLabel": day_label,
                    "isToday": is_today,
                    "slots": slots_payload,
                }
            )

        return {
            "serviceId": str(svc["_id"]),
            "serviceName": svc["serviceName"],
            "serviceCode": svc["serviceCode"],
            "departmentName": svc.get("departmentName", ""),
            "locationId": str(svc["locationId"]),
            "locationName": loc["name"] if loc else "",
            "activeOfficersCount": today_active_officers,
            "avgProcessingMinutes": float(svc.get("avgProcessingMinutes", 6.5)),
            "slotCapacityPerOfficer": int(svc.get("slotCapacityPerOfficer", self._settings.slot_capacity_per_officer)),
            "days": days_payload,
        }

    async def _serialize_service(self, svc: dict[str, Any], dept: dict[str, Any]) -> dict[str, Any]:
        today = local_today_str(self._settings.app_timezone)
        loc = await self._db.locations.find_one({"_id": svc["locationId"]})
        active_counters = await self._scheduler.count_active_officers(
            location_id=svc["locationId"],
            service_id=svc["_id"],
            date_str=today,
        )
        today_active_bookings = await self._db.bookings.count_documents(
            {
                "locationId": svc["locationId"],
                "serviceId": svc["_id"],
                "appointmentDate": today,
                "status": {"$in": list(ACTIVE_BOOKING_STATUSES)},
            }
        )
        avg_slot_q = today_active_bookings // 4
        ml_eta = self._ml.predict_wait_minutes(
            queue_length=avg_slot_q,
            active_officers=max(1, active_counters),
            service_code=svc["serviceCode"],
            avg_processing_duration=float(svc.get("avgProcessingMinutes", 6.5)),
            time_of_day_hour=11.75,
        )
        return {
            "id": str(svc["_id"]),
            "departmentId": str(svc["departmentId"]),
            "departmentName": dept.get("name", svc.get("departmentName", "")),
            "departmentCode": dept.get("code", svc["serviceCode"].split("-")[0]),
            "serviceName": svc["serviceName"],
            "serviceCode": svc["serviceCode"],
            "description": svc.get("description", ""),
            "locationId": str(svc["locationId"]),
            "locationName": loc["name"] if loc else "",
            "requiredDocs": list(svc.get("requiredDocs", [])),
            "formFields": SERVICE_FORM_FIELDS.get(svc["serviceCode"], []),
            "avgProcessingMinutes": round(float(svc.get("avgProcessingMinutes", 6.5)), 2),
            "slotCapacityPerOfficer": int(svc.get("slotCapacityPerOfficer", self._settings.slot_capacity_per_officer)),
            "activeCountersCount": active_counters,
            "mlAvgWaitMinutes": ml_eta,
            "isActive": bool(svc.get("isActive", True)),
        }
