"""Authentication, registration, and profile management service."""

from __future__ import annotations

from typing import Any

from bson import ObjectId

from app.core.config import Settings
from app.core.constants import UserRole, compute_priority_tier
from app.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationFailureError,
)
from app.core.metrics import metrics
from app.core.security import (
    create_access_token,
    hash_password,
    normalize_indian_phone,
    utc_now,
    validate_password_strength,
    verify_password,
)
from app.schemas.auth import (
    AdminLoginRequest,
    CitizenLoginRequest,
    CitizenRegisterRequest,
    OfficerLoginRequest,
    OfficerRegisterRequest,
)
from app.schemas.common import to_object_id
from app.schemas.user import UserProfileUpdateRequest
from app.services.audit_service import AuditService
from app.services.otp_service import OtpService, ensure_utc


def serialize_user(doc: dict[str, Any]) -> dict[str, Any]:
    """Serialize a citizen or admin user document safely (never exposing passwordHash)."""
    tier, reason = compute_priority_tier(doc.get("age"), bool(doc.get("isDisabled", False)))
    created = ensure_utc(doc.get("createdAt"))
    return {
        "id": str(doc["_id"]),
        "name": doc["name"],
        "phone": doc["phone"],
        "isPhoneVerified": bool(doc.get("isPhoneVerified", False)),
        "email": doc.get("email"),
        "age": doc.get("age"),
        "isDisabled": bool(doc.get("isDisabled", False)),
        "priorityTier": tier,
        "priorityReason": reason,
        "role": doc.get("role", UserRole.CITIZEN.value),
        "createdAt": created.isoformat() if created else utc_now().isoformat(),
    }


def serialize_officer(doc: dict[str, Any], *, dept_name: str = "", location_name: str = "", service_names: list[str] | None = None) -> dict[str, Any]:
    """Serialize an officer document safely without passwordHash."""
    att = doc.get("dailyAttendance") or {}
    check_in = att.get("checkInTime")
    if hasattr(check_in, "isoformat"):
        check_in = ensure_utc(check_in).isoformat()
    return {
        "id": str(doc["_id"]),
        "employeeId": doc["employeeId"],
        "name": doc["name"],
        "phone": doc["phone"],
        "departmentId": str(doc["departmentId"]),
        "departmentName": dept_name,
        "locationId": str(doc["locationId"]),
        "locationName": location_name,
        "counterNumber": doc.get("counterNumber"),
        "serviceIds": [str(sid) for sid in doc.get("serviceIds", [])],
        "serviceNames": service_names or [],
        "isApproved": bool(doc.get("isApproved", False)),
        "role": UserRole.OFFICER.value,
        "dailyAttendance": {
            "date": att.get("date"),
            "status": att.get("status"),
            "checkInTime": check_in,
        }
        if att
        else None,
    }


class AuthService:
    """Handles citizen, officer, and admin authentication and profile updates."""

    def __init__(
        self,
        db: Any,
        settings: Settings,
        otp_service: OtpService,
        audit: AuditService,
    ) -> None:
        self._db = db
        self._settings = settings
        self._otp = otp_service
        self._audit = audit

    async def register_citizen(self, payload: CitizenRegisterRequest, ip_address: str | None = None) -> dict[str, Any]:
        if payload.password != payload.confirmPassword:
            raise ValidationFailureError("Password and confirm password do not match.")
        validate_password_strength(payload.password)
        phone = normalize_indian_phone(payload.phone)

        existing_phone = await self._db.users.find_one({"phone": phone})
        if existing_phone:
            raise ConflictError("An account with this phone number already exists.")

        email_norm = payload.email.lower().strip() if payload.email else None
        if email_norm:
            existing_email = await self._db.users.find_one({"email": email_norm})
            if existing_email:
                raise ConflictError("An account with this email already exists.")

        await self._otp.consume_verification_token(phone, "citizen_register", payload.otpVerificationToken)

        now = utc_now()
        doc: dict[str, Any] = {
            "name": payload.name.strip(),
            "phone": phone,
            "isPhoneVerified": True,
            "passwordHash": hash_password(payload.password),
            "age": payload.age,
            "isDisabled": bool(payload.isDisabled),
            "role": UserRole.CITIZEN.value,
            "createdAt": now,
            "updatedAt": now,
        }
        if email_norm:
            doc["email"] = email_norm

        result = await self._db.users.insert_one(doc)
        doc["_id"] = result.inserted_id
        user_view = serialize_user(doc)
        token = create_access_token(
            subject=user_view["id"],
            role=UserRole.CITIZEN.value,
            name=user_view["name"],
            settings=self._settings,
        )
        metrics.inc("citizens_registered_total")
        await self._audit.log(
            actor_id=user_view["id"],
            actor_role=UserRole.CITIZEN.value,
            action="CITIZEN_REGISTERED",
            resource_type="user",
            resource_id=user_view["id"],
            metadata={"phone": phone},
            ip_address=ip_address,
        )
        return {
            "accessToken": token,
            "tokenType": "bearer",
            "expiresInMinutes": self._settings.jwt_expire_minutes,
            "role": UserRole.CITIZEN.value,
            "user": user_view,
        }

    async def login_citizen(self, payload: CitizenLoginRequest, ip_address: str | None = None) -> dict[str, Any]:
        phone = normalize_indian_phone(payload.phone)
        user = await self._db.users.find_one({"phone": phone, "role": UserRole.CITIZEN.value})
        if not user or not verify_password(payload.password, user.get("passwordHash", "")):
            metrics.inc("auth_login_failures_total")
            await self._audit.log(
                actor_id="anonymous",
                actor_role="anonymous",
                action="CITIZEN_LOGIN_FAILED",
                resource_type="user",
                resource_id=phone,
                metadata={"phone": phone},
                ip_address=ip_address,
            )
            raise AuthenticationError("Invalid phone number or password.")

        user_view = serialize_user(user)
        token = create_access_token(
            subject=user_view["id"],
            role=UserRole.CITIZEN.value,
            name=user_view["name"],
            settings=self._settings,
        )
        await self._audit.log(
            actor_id=user_view["id"],
            actor_role=UserRole.CITIZEN.value,
            action="CITIZEN_LOGIN_SUCCESS",
            resource_type="user",
            resource_id=user_view["id"],
            ip_address=ip_address,
        )
        return {
            "accessToken": token,
            "tokenType": "bearer",
            "expiresInMinutes": self._settings.jwt_expire_minutes,
            "role": UserRole.CITIZEN.value,
            "user": user_view,
        }

    async def register_officer(self, payload: OfficerRegisterRequest, ip_address: str | None = None) -> dict[str, Any]:
        if payload.password != payload.confirmPassword:
            raise ValidationFailureError("Password and confirm password do not match.")
        validate_password_strength(payload.password)

        emp_id = payload.employeeId.strip().upper()
        phone = normalize_indian_phone(payload.phone)

        if await self._db.officers.find_one({"employeeId": emp_id}):
            raise ConflictError("An officer with this Employee ID is already registered.")
        if await self._db.officers.find_one({"phone": phone}):
            raise ConflictError("An officer with this phone number is already registered.")

        dept_oid = to_object_id(payload.departmentId)
        loc_oid = to_object_id(payload.locationId)
        if dept_oid is None or loc_oid is None:
            raise ValidationFailureError("Invalid department or location ID.")

        dept = await self._db.departments.find_one({"_id": dept_oid})
        loc = await self._db.locations.find_one({"_id": loc_oid})
        if not dept or not loc:
            raise NotFoundError("Selected department or location does not exist.")

        svc_oids: list[ObjectId] = []
        svc_names: list[str] = []
        for raw_sid in dict.fromkeys(payload.serviceIds):
            sid = to_object_id(raw_sid)
            if sid is None:
                raise ValidationFailureError(f"Invalid service ID: {raw_sid}")
            svc = await self._db.services.find_one({"_id": sid, "departmentId": dept_oid})
            if not svc:
                raise ValidationFailureError("All selected services must belong to the chosen department.")
            svc_oids.append(sid)
            svc_names.append(svc["serviceName"])

        await self._otp.consume_verification_token(phone, "officer_register", payload.otpVerificationToken)

        now = utc_now()
        doc = {
            "employeeId": emp_id,
            "name": payload.name.strip(),
            "phone": phone,
            "isPhoneVerified": True,
            "passwordHash": hash_password(payload.password),
            "departmentId": dept_oid,
            "locationId": loc_oid,
            "counterNumber": payload.counterNumber,
            "serviceIds": svc_oids,
            "isApproved": False,
            "dailyAttendance": None,
            "createdAt": now,
            "updatedAt": now,
        }
        result = await self._db.officers.insert_one(doc)
        doc["_id"] = result.inserted_id
        officer_view = serialize_officer(
            doc,
            dept_name=dept["name"],
            location_name=loc["name"],
            service_names=svc_names,
        )
        await self._audit.log(
            actor_id=officer_view["id"],
            actor_role=UserRole.OFFICER.value,
            action="OFFICER_REGISTERED_PENDING_APPROVAL",
            resource_type="officer",
            resource_id=officer_view["id"],
            metadata={"employeeId": emp_id, "department": dept["name"], "location": loc["name"]},
            ip_address=ip_address,
        )
        return officer_view

    async def login_officer(self, payload: OfficerLoginRequest, ip_address: str | None = None) -> dict[str, Any]:
        emp_id = payload.employeeId.strip().upper()
        officer = await self._db.officers.find_one({"employeeId": emp_id})
        if not officer or not verify_password(payload.password, officer.get("passwordHash", "")):
            metrics.inc("auth_login_failures_total")
            raise AuthenticationError("Invalid Employee ID or password.")
        if not officer.get("isApproved", False):
            raise AuthorizationError("Your officer account is pending admin approval.")

        dept = await self._db.departments.find_one({"_id": officer["departmentId"]})
        loc = await self._db.locations.find_one({"_id": officer["locationId"]})
        services = await self._db.services.find({"_id": {"$in": officer.get("serviceIds", [])}}).to_list(length=50)
        officer_view = serialize_officer(
            officer,
            dept_name=dept["name"] if dept else "",
            location_name=loc["name"] if loc else "",
            service_names=[s["serviceName"] for s in services],
        )
        token = create_access_token(
            subject=officer_view["id"],
            role=UserRole.OFFICER.value,
            name=officer_view["name"],
            settings=self._settings,
            extra_claims={"employeeId": emp_id, "locationId": officer_view["locationId"]},
        )
        await self._audit.log(
            actor_id=officer_view["id"],
            actor_role=UserRole.OFFICER.value,
            action="OFFICER_LOGIN_SUCCESS",
            resource_type="officer",
            resource_id=officer_view["id"],
            ip_address=ip_address,
        )
        return {
            "accessToken": token,
            "tokenType": "bearer",
            "expiresInMinutes": self._settings.jwt_expire_minutes,
            "role": UserRole.OFFICER.value,
            "user": officer_view,
        }

    async def login_admin(self, payload: AdminLoginRequest, ip_address: str | None = None) -> dict[str, Any]:
        ident = payload.identifier.strip()
        query: dict[str, Any]
        if "@" in ident:
            query = {"email": ident.lower(), "role": UserRole.ADMIN.value}
        else:
            try:
                norm_phone = normalize_indian_phone(ident)
                query = {"phone": norm_phone, "role": UserRole.ADMIN.value}
            except ValidationFailureError:
                query = {"email": ident.lower(), "role": UserRole.ADMIN.value}

        admin = await self._db.users.find_one(query)
        if not admin or not verify_password(payload.password, admin.get("passwordHash", "")):
            metrics.inc("auth_login_failures_total")
            raise AuthenticationError("Invalid admin credentials.")

        admin_view = serialize_user(admin)
        token = create_access_token(
            subject=admin_view["id"],
            role=UserRole.ADMIN.value,
            name=admin_view["name"],
            settings=self._settings,
        )
        await self._audit.log(
            actor_id=admin_view["id"],
            actor_role=UserRole.ADMIN.value,
            action="ADMIN_LOGIN_SUCCESS",
            resource_type="user",
            resource_id=admin_view["id"],
            ip_address=ip_address,
        )
        return {
            "accessToken": token,
            "tokenType": "bearer",
            "expiresInMinutes": self._settings.jwt_expire_minutes,
            "role": UserRole.ADMIN.value,
            "user": admin_view,
        }

    async def get_user_profile(self, user_id: str) -> dict[str, Any]:
        oid = to_object_id(user_id)
        if oid is None:
            raise NotFoundError("User not found.")
        user = await self._db.users.find_one({"_id": oid})
        if not user:
            raise NotFoundError("User not found.")
        return serialize_user(user)

    async def update_user_profile(
        self,
        user_id: str,
        payload: UserProfileUpdateRequest,
        ip_address: str | None = None,
    ) -> dict[str, Any]:
        oid = to_object_id(user_id)
        if oid is None:
            raise NotFoundError("User not found.")
        user = await self._db.users.find_one({"_id": oid})
        if not user:
            raise NotFoundError("User not found.")

        updates: dict[str, Any] = {}
        changed_fields: list[str] = []

        if payload.name is not None:
            updates["name"] = payload.name.strip()
            changed_fields.append("name")

        if payload.email is not None:
            email_norm = payload.email.lower().strip()
            if email_norm != user.get("email"):
                conflict = await self._db.users.find_one({"email": email_norm, "_id": {"$ne": oid}})
                if conflict:
                    raise ConflictError("Email address is already in use.")
                updates["email"] = email_norm
                changed_fields.append("email")

        if payload.age is not None:
            updates["age"] = payload.age
            changed_fields.append("age")

        if payload.isDisabled is not None:
            updates["isDisabled"] = bool(payload.isDisabled)
            changed_fields.append("isDisabled")

        if payload.phone is not None:
            new_phone = normalize_indian_phone(payload.phone)
            if new_phone != user.get("phone"):
                if not payload.otpVerificationToken:
                    raise ValidationFailureError("OTP verification is required to change your mobile number.")
                conflict = await self._db.users.find_one({"phone": new_phone, "_id": {"$ne": oid}})
                if conflict:
                    raise ConflictError("Mobile number is already linked to another account.")
                await self._otp.consume_verification_token(new_phone, "phone_change", payload.otpVerificationToken)
                updates["phone"] = new_phone
                updates["isPhoneVerified"] = True
                changed_fields.append("phone")

        if payload.newPassword is not None:
            if not payload.currentPassword:
                raise ValidationFailureError("Current password is required to set a new password.")
            if payload.newPassword != payload.confirmNewPassword:
                raise ValidationFailureError("New password and confirm password do not match.")
            if not verify_password(payload.currentPassword, user.get("passwordHash", "")):
                raise AuthenticationError("Current password is incorrect.")
            validate_password_strength(payload.newPassword)
            updates["passwordHash"] = hash_password(payload.newPassword)
            changed_fields.append("password")

        if not updates:
            return serialize_user(user)

        updates["updatedAt"] = utc_now()
        await self._db.users.update_one({"_id": oid}, {"$set": updates})
        updated = await self._db.users.find_one({"_id": oid})
        await self._audit.log(
            actor_id=user_id,
            actor_role=user.get("role", UserRole.CITIZEN.value),
            action="USER_PROFILE_UPDATED",
            resource_type="user",
            resource_id=user_id,
            metadata={"changedFields": changed_fields},
            ip_address=ip_address,
        )
        return serialize_user(updated)
