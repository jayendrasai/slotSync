"""Unit tests for password hashing, JWT integrity, phone normalization, and OTP rate limits."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.exceptions import AuthenticationError, RateLimitError, ValidationFailureError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    normalize_indian_phone,
    validate_password_strength,
    verify_password,
)
from app.db.client import DatabaseManager
from app.services.otp_service import OtpService


def test_password_hash_and_verify() -> None:
    hashed = hash_password("StrongPass@1")
    assert hashed != "StrongPass@1"
    assert verify_password("StrongPass@1", hashed) is True
    assert verify_password("WrongPass@1", hashed) is False


def test_password_strength_validation() -> None:
    validate_password_strength("ValidPass1")
    with pytest.raises(ValidationFailureError):
        validate_password_strength("short1A")
    with pytest.raises(ValidationFailureError):
        validate_password_strength("lowercaseonly1")


def test_phone_normalization() -> None:
    assert normalize_indian_phone("9876543210") == "+919876543210"
    assert normalize_indian_phone("+91 98765-43210") == "+919876543210"
    assert normalize_indian_phone("09876543210") == "+919876543210"
    with pytest.raises(ValidationFailureError):
        normalize_indian_phone("1234567890")


def test_jwt_create_decode_and_tamper_rejection() -> None:
    settings = Settings(env="testing", storage_mode="memory", jwt_secret="a-very-long-testing-secret-value-123456")
    token = create_access_token(subject="u123", role="citizen", name="Ravi", settings=settings)
    claims = decode_access_token(token, settings)
    assert claims["sub"] == "u123"
    assert claims["role"] == "citizen"
    with pytest.raises(AuthenticationError):
        decode_access_token(token + "tampered", settings)


def test_production_config_fails_closed() -> None:
    with pytest.raises(RuntimeError):
        Settings(env="production", enable_otp_debug=True, jwt_secret="prod-secret-key-min-32-chars-xxxxxxxxxxxx")


@pytest.mark.asyncio
async def test_otp_lifecycle_and_rate_limit() -> None:
    settings = Settings(
        env="testing",
        storage_mode="memory",
        jwt_secret="otp-secret-key-for-testing-min-32-chars!",
        enable_otp_debug=True,
        otp_max_sends_per_window=2,
        otp_max_verify_attempts=2,
    )
    mgr = DatabaseManager(settings)
    await mgr.connect()
    try:
        otp_svc = OtpService(mgr.db, settings)
        sent1 = await otp_svc.send_otp("9876543299", "citizen_register")
        assert sent1["devOtp"] is not None and len(sent1["devOtp"]) == 6

        # Wrong OTP increments attempts.
        with pytest.raises(ValidationFailureError):
            await otp_svc.verify_otp("9876543299", "000000" if sent1["devOtp"] != "000000" else "111111", "citizen_register")

        # Valid OTP succeeds and token is single-use.
        verified = await otp_svc.verify_otp("9876543299", sent1["devOtp"], "citizen_register")
        assert verified["verified"] is True
        await otp_svc.consume_verification_token("+919876543299", "citizen_register", verified["verificationToken"])
        with pytest.raises(ValidationFailureError):
            await otp_svc.consume_verification_token("+919876543299", "citizen_register", verified["verificationToken"])

        # Second send succeeds, third triggers rate limit.
        await otp_svc.send_otp("9876543299", "citizen_register")
        with pytest.raises(RateLimitError):
            await otp_svc.send_otp("9876543299", "citizen_register")
    finally:
        await mgr.close()
