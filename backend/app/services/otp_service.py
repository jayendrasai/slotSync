"""Simulated 6-digit SMS OTP service with 5-minute TTL and rate limiting."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.config import Settings
from app.core.exceptions import RateLimitError, ValidationFailureError
from app.core.logging import get_logger
from app.core.metrics import metrics
from app.core.security import (
    generate_otp,
    hash_otp,
    normalize_indian_phone,
    utc_now,
    verify_otp_digest,
)

logger = get_logger("slotsync.otp")


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize naive datetimes returned by MongoDB drivers to UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class OtpService:
    """Handles OTP generation, rate limiting, hashing, and single-use verification tokens."""

    def __init__(self, db: Any, settings: Settings) -> None:
        self._db = db
        self._settings = settings

    async def send_otp(self, raw_phone: str, purpose: str) -> dict[str, Any]:
        """Generate and store a hashed 6-digit OTP with send-rate enforcement."""
        phone = normalize_indian_phone(raw_phone)
        now = utc_now()
        window_start = now - timedelta(seconds=self._settings.otp_rate_window_seconds)

        recent_count = await self._db.otp_codes.count_documents(
            {
                "phone": phone,
                "purpose": purpose,
                "createdAt": {"$gte": window_start},
            }
        )
        if recent_count >= self._settings.otp_max_sends_per_window:
            metrics.inc("otp_rate_limited_total")
            raise RateLimitError(
                "Too many OTP requests for this phone number. Please wait before trying again."
            )

        otp_code = generate_otp()
        otp_hash = hash_otp(otp_code, self._settings.jwt_secret)
        expires_at = now + timedelta(seconds=self._settings.otp_expire_seconds)

        await self._db.otp_codes.insert_one(
            {
                "phone": phone,
                "purpose": purpose,
                "otpHash": otp_hash,
                "attempts": 0,
                "consumed": False,
                "verificationTokenHash": None,
                "createdAt": now,
                "expiresAt": expires_at,
            }
        )
        metrics.inc("otp_sent_total")

        # Simulated SMS delivery logged for prototype inspection without leaking in prod.
        if self._settings.enable_otp_debug:
            logger.info("sms_otp_simulated", extra={"phone": phone, "purpose": purpose, "devOtp": otp_code})
        else:
            logger.info("sms_otp_dispatched", extra={"phone": phone, "purpose": purpose})

        return {
            "message": "OTP sent successfully. Valid for 5 minutes.",
            "phone": phone,
            "expiresInSeconds": self._settings.otp_expire_seconds,
            "devOtp": otp_code if self._settings.enable_otp_debug else None,
        }

    async def verify_otp(self, raw_phone: str, otp_code: str, purpose: str) -> dict[str, Any]:
        """Verify latest unconsumed OTP and mint a short-lived single-use verification token."""
        phone = normalize_indian_phone(raw_phone)
        now = utc_now()

        record = await self._db.otp_codes.find_one(
            {"phone": phone, "purpose": purpose, "consumed": False},
            sort=[("createdAt", -1)],
        )
        if not record:
            raise ValidationFailureError("No active OTP found. Please request a new OTP.")

        expires_at = ensure_utc(record.get("expiresAt"))
        if expires_at is None or expires_at < now:
            raise ValidationFailureError("OTP has expired. Please request a new OTP.")

        attempts = int(record.get("attempts", 0))
        if attempts >= self._settings.otp_max_verify_attempts:
            raise RateLimitError("Maximum OTP verification attempts exceeded. Request a new OTP.")

        if not verify_otp_digest(otp_code, record["otpHash"], self._settings.jwt_secret):
            await self._db.otp_codes.update_one({"_id": record["_id"]}, {"$inc": {"attempts": 1}})
            remaining = max(0, self._settings.otp_max_verify_attempts - attempts - 1)
            raise ValidationFailureError(f"Invalid OTP code. {remaining} attempts remaining.")

        verification_token = secrets.token_urlsafe(24)
        token_hash = hash_otp(verification_token, self._settings.jwt_secret)
        token_expires = now + timedelta(minutes=10)

        await self._db.otp_codes.update_one(
            {"_id": record["_id"]},
            {
                "$set": {
                    "consumed": True,
                    "verifiedAt": now,
                    "verificationTokenHash": token_hash,
                    "verificationTokenUsed": False,
                    "verificationExpiresAt": token_expires,
                }
            },
        )
        metrics.inc("otp_verified_total")
        return {"verified": True, "phone": phone, "verificationToken": verification_token}

    async def consume_verification_token(self, phone: str, purpose: str, token: str) -> None:
        """Atomically consume a verified OTP token before creating/updating an account."""
        now = utc_now()
        token_hash = hash_otp(token, self._settings.jwt_secret)
        record = await self._db.otp_codes.find_one_and_update(
            {
                "phone": phone,
                "purpose": purpose,
                "verificationTokenHash": token_hash,
                "verificationTokenUsed": False,
            },
            {"$set": {"verificationTokenUsed": True, "tokenConsumedAt": now}},
        )
        if not record:
            raise ValidationFailureError("Phone verification token is invalid or already used.")
        ver_exp = ensure_utc(record.get("verificationExpiresAt"))
        if ver_exp is None or ver_exp < now:
            raise ValidationFailureError("Phone verification expired. Please verify your phone again.")
