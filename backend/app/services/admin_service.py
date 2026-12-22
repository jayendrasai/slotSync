"""Admin governance service: officer approvals, services CRUD, KPIs, ML lab, audit logs."""

from __future__ import annotations

from typing import Any

from app.core.config import Settings
from app.core.constants import BookingStatus, SLOT_MAP
from app.core.exceptions import ConflictError, NotFoundError, ValidationFailureError
from app.core.security import local_today_str, utc_now
from app.ml.model_service import WaitTimeModelService
from app.schemas.admin import OfficerApprovalRequest, ServiceCreateRequest, ServiceUpdateRequest
from app.schemas.common import to_object_id
from app.services.audit_service import AuditService
from app.services.auth_service import serialize_officer
from app.services.otp_service import ensure_utc
from app.services.scheduler_service import AdaptiveSchedulerService


class AdminService:
    """Governance operations restricted to the `admin` role."""

    def __init__(
        self,
        db: Any,
        settings: Settings,
        ml_service: WaitTimeModelService,
        scheduler: AdaptiveSchedulerService,
        audit: AuditService,
    ) -> None:
        self._db = db
        self._settings = settings
        self._ml = ml_service
        self._scheduler = scheduler
        self._audit = audit

    async def list_officers(self) -> list[dict[str, Any]]:
        docs = await self._db.officers.find({}, sort=[("isApproved", 1), ("createdAt", -1)]).to_list(length=300)
        results: list[dict[str, Any]] = []
        for doc in docs:
            dept = await self._db.departments.find_one({"_id": doc["departmentId"]})
            loc = await self._db.locations.find_one({"_id": doc["locationId"]})
            services = await self._db.services.find({"_id": {"$in": doc.get("serviceIds", [])}}).to_list(length=50)
            results.append(
                serialize_officer(
                    doc,
                    dept_name=dept["name"] if dept else "",
                    location_name=loc["name"] if loc else "",
                    service_names=[s["serviceName"] for s in services],
                )
            )
        return results

    async def approve_officer(
        self,
        *,
        admin_id: str,
        officer_id: str,
        payload: OfficerApprovalRequest,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        o_oid = to_object_id(officer_id)
        if o_oid is None:
            raise ValidationFailureError("Invalid officer ID.")
        officer = await self._db.officers.find_one({"_id": o_oid})
        if not officer:
            raise NotFoundError("Officer not found.")

        was_approved = bool(officer.get("isApproved", False))
        update_doc: dict[str, Any] = {
            "isApproved": payload.isApproved,
            "updatedAt": utc_now(),
        }
        if payload.counterNumber is not None:
            update_doc["counterNumber"] = payload.counterNumber

        await self._db.officers.update_one({"_id": o_oid}, {"$set": update_doc})
        updated = await self._db.officers.find_one({"_id": o_oid})

        # If revoking an approved officer, recalculate capacity & trigger adaptive rescheduling if needed.
        reschedule_summary = None
        if was_approved and not payload.isApproved:
            reschedule_summary = await self._scheduler.handle_officer_absence(
                officer=updated,
                date_str=local_today_str(self._settings.app_timezone),
                actor_id=admin_id,
                actor_role="admin",
                ip_address=ip_address,
            )

        await self._audit.log(
            actor_id=admin_id,
            actor_role="admin",
            action="OFFICER_APPROVAL_UPDATED",
            resource_type="officer",
            resource_id=officer_id,
            metadata={
                "employeeId": officer["employeeId"],
                "isApproved": payload.isApproved,
                "counterNumber": update_doc.get("counterNumber", officer.get("counterNumber")),
                "note": payload.note,
            },
            ip_address=ip_address,
        )

        dept = await self._db.departments.find_one({"_id": updated["departmentId"]})
        loc = await self._db.locations.find_one({"_id": updated["locationId"]})
        services = await self._db.services.find({"_id": {"$in": updated.get("serviceIds", [])}}).to_list(length=50)
        view = serialize_officer(
            updated,
            dept_name=dept["name"] if dept else "",
            location_name=loc["name"] if loc else "",
            service_names=[s["serviceName"] for s in services],
        )
        if reschedule_summary:
            view["rescheduleSummary"] = reschedule_summary
        return view

    async def get_analytics(self) -> dict[str, Any]:
        today = local_today_str(self._settings.app_timezone)
        all_bookings = await self._db.bookings.find({}).to_list(length=5000)
        depts = await self._db.departments.find({}, sort=[("order", 1)]).to_list(length=50)
        officers = await self._db.officers.find({}).to_list(length=500)
        services = await self._db.services.find({}).to_list(length=200)

        svc_dept_map = {str(s["_id"]): s.get("departmentName", "Unknown") for s in services}

        status_counts: dict[str, int] = {st.value: 0 for st in BookingStatus}
        pred_waits: list[float] = []
        actual_waits: list[float] = []

        dept_buckets: dict[str, dict[str, Any]] = {
            d["name"]: {
                "departmentName": d["name"],
                "departmentCode": d["code"],
                "totalBookings": 0,
                "completedBookings": 0,
                "activeBookings": 0,
                "rescheduleRequired": 0,
                "avgPredictedWaitMinutes": 0.0,
                "avgActualWaitMinutes": 0.0,
                "activeOfficers": 0,
                "totalOfficers": 0,
                "_pred_list": [],
                "_actual_list": [],
            }
            for d in depts
        }

        for b in all_bookings:
            st = b.get("status", "")
            if st in status_counts:
                status_counts[st] += 1
            pw = float(b.get("predictedWaitMinutes") or 0)
            pred_waits.append(pw)
            aw = b.get("actualWaitMinutes")
            if aw is not None:
                actual_waits.append(float(aw))

            d_name = b.get("departmentName") or svc_dept_map.get(str(b.get("serviceId")), "")
            bucket = dept_buckets.get(d_name)
            if bucket is not None:
                bucket["totalBookings"] += 1
                if st == BookingStatus.COMPLETED.value:
                    bucket["completedBookings"] += 1
                elif st in (BookingStatus.CONFIRMED.value, BookingStatus.IN_PROGRESS.value):
                    bucket["activeBookings"] += 1
                elif st == BookingStatus.RESCHEDULE_REQUIRED.value:
                    bucket["rescheduleRequired"] += 1
                bucket["_pred_list"].append(pw)
                if aw is not None:
                    bucket["_actual_list"].append(float(aw))

        dept_id_name = {str(d["_id"]): d["name"] for d in depts}
        active_officers_total = 0
        pending_officers_total = 0

        for off in officers:
            if not off.get("isApproved", False):
                pending_officers_total += 1
            d_name = dept_id_name.get(str(off.get("departmentId")), "")
            bucket = dept_buckets.get(d_name)
            att = off.get("dailyAttendance") or {}
            is_active_today = bool(
                off.get("isApproved", False)
                and not (att.get("date") == today and att.get("status") == "absent")
            )
            if is_active_today:
                active_officers_total += 1
            if bucket is not None:
                bucket["totalOfficers"] += 1
                if is_active_today:
                    bucket["activeOfficers"] += 1

        dept_stats: list[dict[str, Any]] = []
        for bucket in dept_buckets.values():
            plist = bucket.pop("_pred_list")
            alist = bucket.pop("_actual_list")
            bucket["avgPredictedWaitMinutes"] = round(sum(plist) / len(plist), 1) if plist else 0.0
            bucket["avgActualWaitMinutes"] = round(sum(alist) / len(alist), 1) if alist else 0.0
            dept_stats.append(bucket)

        return {
            "summary": {
                "totalBookings": len(all_bookings),
                "activeBookings": status_counts[BookingStatus.CONFIRMED.value] + status_counts[BookingStatus.IN_PROGRESS.value],
                "completedBookings": status_counts[BookingStatus.COMPLETED.value],
                "noShowBookings": status_counts[BookingStatus.NO_SHOW.value],
                "rescheduleRequiredBookings": status_counts[BookingStatus.RESCHEDULE_REQUIRED.value],
                "cancelledBookings": status_counts[BookingStatus.CANCELLED.value],
                "avgPredictedWaitMinutes": round(sum(pred_waits) / len(pred_waits), 1) if pred_waits else 0.0,
                "avgActualWaitMinutes": round(sum(actual_waits) / len(actual_waits), 1) if actual_waits else 0.0,
                "activeOfficersCount": active_officers_total,
                "pendingOfficersCount": pending_officers_total,
            },
            "statusBreakdown": status_counts,
            "byDepartment": dept_stats,
            "mlMetrics": self._ml.metadata,
        }

    async def list_services(self) -> list[dict[str, Any]]:
        docs = await self._db.services.find({}, sort=[("departmentName", 1), ("serviceName", 1)]).to_list(length=200)
        locs = {str(l["_id"]): l["name"] for l in await self._db.locations.find({}).to_list(length=50)}
        return [
            {
                "id": str(s["_id"]),
                "departmentId": str(s["departmentId"]),
                "departmentName": s.get("departmentName", ""),
                "locationId": str(s["locationId"]),
                "locationName": locs.get(str(s["locationId"]), ""),
                "serviceName": s["serviceName"],
                "serviceCode": s["serviceCode"],
                "description": s.get("description", ""),
                "requiredDocs": s.get("requiredDocs", []),
                "avgProcessingMinutes": round(float(s.get("avgProcessingMinutes", 6.5)), 2),
                "slotCapacityPerOfficer": int(s.get("slotCapacityPerOfficer", self._settings.slot_capacity_per_officer)),
                "isActive": bool(s.get("isActive", True)),
            }
            for s in docs
        ]

    async def create_service(self, *, admin_id: str, payload: ServiceCreateRequest, ip_address: str | None = None) -> dict[str, Any]:
        dept_oid = to_object_id(payload.departmentId)
        loc_oid = to_object_id(payload.locationId)
        if not dept_oid or not loc_oid:
            raise ValidationFailureError("Invalid department or location ID.")
        dept = await self._db.departments.find_one({"_id": dept_oid})
        loc = await self._db.locations.find_one({"_id": loc_oid})
        if not dept or not loc:
            raise NotFoundError("Department or location not found.")

        existing = await self._db.services.find_one({"locationId": loc_oid, "serviceCode": payload.serviceCode})
        if existing:
            raise ConflictError("A service with this code already exists at the selected location.")

        doc = {
            "departmentId": dept_oid,
            "departmentName": dept["name"],
            "locationId": loc_oid,
            "serviceName": payload.serviceName.strip(),
            "serviceCode": payload.serviceCode.strip().upper(),
            "description": payload.description.strip(),
            "requiredDocs": [d.strip() for d in payload.requiredDocs if d.strip()],
            "avgProcessingMinutes": float(payload.avgProcessingMinutes),
            "slotCapacityPerOfficer": int(payload.slotCapacityPerOfficer),
            "isActive": True,
            "createdAt": utc_now(),
        }
        ins = await self._db.services.insert_one(doc)
        await self._audit.log(
            actor_id=admin_id,
            actor_role="admin",
            action="SERVICE_CREATED",
            resource_type="service",
            resource_id=str(ins.inserted_id),
            metadata={"serviceCode": doc["serviceCode"], "location": loc["name"]},
            ip_address=ip_address,
        )
        return {
            "id": str(ins.inserted_id),
            "departmentId": str(dept_oid),
            "departmentName": dept["name"],
            "locationId": str(loc_oid),
            "locationName": loc["name"],
            "serviceName": doc["serviceName"],
            "serviceCode": doc["serviceCode"],
            "description": doc["description"],
            "requiredDocs": doc["requiredDocs"],
            "avgProcessingMinutes": doc["avgProcessingMinutes"],
            "slotCapacityPerOfficer": doc["slotCapacityPerOfficer"],
            "isActive": True,
        }

    async def update_service(
        self,
        *,
        admin_id: str,
        service_id: str,
        payload: ServiceUpdateRequest,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        s_oid = to_object_id(service_id)
        if s_oid is None:
            raise ValidationFailureError("Invalid service ID.")
        svc = await self._db.services.find_one({"_id": s_oid})
        if not svc:
            raise NotFoundError("Service not found.")

        updates: dict[str, Any] = {}
        if payload.serviceName is not None:
            updates["serviceName"] = payload.serviceName.strip()
        if payload.description is not None:
            updates["description"] = payload.description.strip()
        if payload.requiredDocs is not None:
            updates["requiredDocs"] = [d.strip() for d in payload.requiredDocs if d.strip()]
        if payload.avgProcessingMinutes is not None:
            updates["avgProcessingMinutes"] = float(payload.avgProcessingMinutes)
        if payload.slotCapacityPerOfficer is not None:
            updates["slotCapacityPerOfficer"] = int(payload.slotCapacityPerOfficer)
        if payload.isActive is not None:
            updates["isActive"] = bool(payload.isActive)

        if updates:
            updates["updatedAt"] = utc_now()
            await self._db.services.update_one({"_id": s_oid}, {"$set": updates})
            await self._audit.log(
                actor_id=admin_id,
                actor_role="admin",
                action="SERVICE_UPDATED",
                resource_type="service",
                resource_id=service_id,
                metadata={"fields": list(updates.keys())},
                ip_address=ip_address,
            )

        updated = await self._db.services.find_one({"_id": s_oid})
        loc = await self._db.locations.find_one({"_id": updated["locationId"]})
        return {
            "id": str(updated["_id"]),
            "departmentId": str(updated["departmentId"]),
            "departmentName": updated.get("departmentName", ""),
            "locationId": str(updated["locationId"]),
            "locationName": loc["name"] if loc else "",
            "serviceName": updated["serviceName"],
            "serviceCode": updated["serviceCode"],
            "description": updated.get("description", ""),
            "requiredDocs": updated.get("requiredDocs", []),
            "avgProcessingMinutes": round(float(updated.get("avgProcessingMinutes", 6.5)), 2),
            "slotCapacityPerOfficer": int(updated.get("slotCapacityPerOfficer", self._settings.slot_capacity_per_officer)),
            "isActive": bool(updated.get("isActive", True)),
        }

    async def retrain_ml_model(self, *, admin_id: str, ip_address: str | None = None) -> dict[str, Any]:
        """Retrain GradientBoostingRegressor incorporating completed real booking logs."""
        completed = await self._db.bookings.find(
            {"status": BookingStatus.COMPLETED.value, "actualWaitMinutes": {"$ne": None}}
        ).to_list(length=5000)

        historical_records: list[dict[str, Any]] = []
        for b in completed:
            slot_def = SLOT_MAP.get(b.get("slotPeriod", ""))
            historical_records.append(
                {
                    "queueLength": b.get("historicalQueueLength", 5),
                    "activeOfficers": b.get("historicalActiveOfficers", 2),
                    "serviceCode": b.get("serviceCode", "RTO-LR"),
                    "avgProcessingDuration": b.get("processingMinutes", 6.5),
                    "timeOfDayHour": slot_def.midpoint_hour if slot_def else 11.5,
                    "actualWaitMinutes": b.get("actualWaitMinutes"),
                }
            )

        meta = self._ml.train_and_persist(historical_records=historical_records)
        await self._audit.log(
            actor_id=admin_id,
            actor_role="admin",
            action="ML_MODEL_RETRAINED",
            resource_type="ml_model",
            resource_id="wait_time_model",
            metadata={"mae": meta["mae"], "rmse": meta["rmse"], "r2": meta["r2"], "historicalSamples": meta["historicalSamples"]},
            ip_address=ip_address,
        )
        return meta

    async def list_audit_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        safe_limit = max(1, min(250, limit))
        docs = await self._db.audit_logs.find({}, sort=[("timestamp", -1)]).to_list(length=safe_limit)
        return [
            {
                "id": str(doc["_id"]),
                "actorId": doc.get("actorId", ""),
                "actorRole": doc.get("actorRole", ""),
                "action": doc.get("action", ""),
                "resourceType": doc.get("resourceType", ""),
                "resourceId": doc.get("resourceId", ""),
                "metadata": doc.get("metadata", {}),
                "requestId": doc.get("requestId", "-"),
                "ipAddress": doc.get("ipAddress"),
                "timestamp": (ensure_utc(doc.get("timestamp")) or utc_now()).isoformat(),
            }
            for doc in docs
        ]
