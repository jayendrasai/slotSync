"""Cryptographic security helpers for passwords, JWTs, OTPs, and phone validation."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import Settings
from app.core.exceptions import AuthenticationError, ValidationFailureError

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
_PHONE_DIGITS_RE = re.compile(r"^[6-9]\d{9}$")
_PASSWORD_UPPER_RE = re.compile(r"[A-Z]")
_PASSWORD_LOWER_RE = re.compile(r"[a-z]")
_PASSWORD_DIGIT_RE = re.compile(r"\d")


def utc_now() -> datetime:
    """Return timezone-aware current UTC datetime."""
    return datetime.now(timezone.utc)


def local_today_str(tz_name: str = "Asia/Kolkata") -> str:
    """Return today's ISO date string (YYYY-MM-DD) in configured government office timezone."""
    return datetime.now(ZoneInfo(tz_name)).date().isoformat()


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return _pwd_context.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify plaintext password against bcrypt hash safely."""
    try:
        return _pwd_context.verify(plain_password, password_hash)
    except Exception:
        return False


def validate_password_strength(password: str) -> None:
    """Enforce baseline password complexity requirements."""
    if len(password) < 8:
        raise ValidationFailureError("Password must be at least 8 characters long.")
    if len(password.encode("utf-8")) > 72:
        raise ValidationFailureError("Password must not exceed 72 bytes.")
    if not (_PASSWORD_UPPER_RE.search(password) and _PASSWORD_LOWER_RE.search(password) and _PASSWORD_DIGIT_RE.search(password)):
        raise ValidationFailureError("Password must contain uppercase, lowercase, and numeric characters.")


def normalize_indian_phone(raw_phone: str) -> str:
    """Normalize a 10-digit Indian mobile number into canonical `+91XXXXXXXXXX` format."""
    cleaned = re.sub(r"[\s\-()]", "", raw_phone or "")
    if cleaned.startswith("+91"):
        digits = cleaned[3:]
    elif cleaned.startswith("91") and len(cleaned) == 12:
        digits = cleaned[2:]
    elif cleaned.startswith("0") and len(cleaned) == 11:
        digits = cleaned[1:]
    else:
        digits = cleaned

    if not _PHONE_DIGITS_RE.match(digits):
        raise ValidationFailureError("Phone number must be a valid 10-digit Indian mobile number.")
    return f"+91{digits}"


def generate_otp() -> str:
    """Generate a cryptographically random 6-digit numeric OTP."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(otp: str, secret: str) -> str:
    """Compute keyed SHA-256 digest of an OTP so plaintext codes are never persisted."""
    return hmac.new(secret.encode("utf-8"), otp.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_otp_digest(otp: str, stored_hash: str, secret: str) -> bool:
    """Constant-time verification of a submitted OTP against its stored digest."""
    candidate = hash_otp(otp, secret)
    return hmac.compare_digest(candidate, stored_hash)


def create_access_token(
    *,
    subject: str,
    role: str,
    name: str,
    settings: Settings,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Issue a signed JWT access token containing identity, role, and unique jti."""
    now = utc_now()
    expires = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "name": name,
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Verify JWT signature/expiry and return claims; fails closed on any error."""
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise AuthenticationError("Invalid or expired authentication token.") from exc

    if not claims.get("sub") or not claims.get("role"):
        raise AuthenticationError("Authentication token is missing required claims.")
    return claims
