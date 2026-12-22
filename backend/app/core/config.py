"""Application configuration with fail-closed validation via Pydantic Settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration loaded from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    env: Literal["development", "testing", "staging", "production"] = "development"
    app_name: str = "SlotSync API"
    app_version: str = "1.0.0"
    app_timezone: str = "Asia/Kolkata"

    storage_mode: Literal["mongodb", "memory"] = "mongodb"
    mongodb_uri: str = "mongodb://127.0.0.1:27017"
    mongodb_db: str = "slotsync"
    auto_create_indexes: bool = True

    jwt_secret: str = Field(
        default="dev-only-insecure-secret-change-in-production-min-32-chars",
        min_length=32,
    )
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    jwt_expire_minutes: int = Field(default=480, ge=5, le=10080)
    require_ws_auth: bool = True

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Prototype flags — strictly blocked in production.
    enable_otp_debug: bool = True
    enable_demo_mode: bool = True
    allow_grace_override: bool = True

    # Core queue & adaptive scheduler parameters
    slot_capacity_per_officer: int = Field(default=15, ge=1, le=200)
    booking_batch_window_ms: int = Field(default=100, ge=0, le=500)
    scheduler_alpha: float = Field(default=4.0, ge=0.0, le=60.0)
    no_show_grace_seconds: int = Field(default=300, ge=0, le=1800)

    # OTP security controls
    otp_expire_seconds: int = Field(default=300, ge=60, le=900)
    otp_max_sends_per_window: int = Field(default=3, ge=1, le=20)
    otp_rate_window_seconds: int = Field(default=600, ge=60, le=3600)
    otp_max_verify_attempts: int = Field(default=5, ge=1, le=10)

    # ML artifact configuration
    ml_model_path: str = "app/ml/artifacts/wait_time_model.pkl"
    ml_metadata_path: str = "app/ml/artifacts/model_metadata.json"
    ml_synthetic_samples: int = Field(default=3000, ge=500, le=50000)

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins cleanly."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        """Fail closed if insecure development defaults leak into production."""
        if self.env == "production":
            insecure_markers = ("CHANGE_ME", "dev-only-insecure-secret")
            if any(marker in self.jwt_secret for marker in insecure_markers):
                raise RuntimeError("Production JWT_SECRET must be replaced with a cryptographically random value.")
            if self.enable_otp_debug:
                raise RuntimeError("ENABLE_OTP_DEBUG must be false in production.")
            if self.enable_demo_mode:
                raise RuntimeError("ENABLE_DEMO_MODE must be false in production.")
            if self.allow_grace_override:
                raise RuntimeError("ALLOW_GRACE_OVERRIDE must be false in production.")
            if not self.require_ws_auth:
                raise RuntimeError("REQUIRE_WS_AUTH must be true in production.")
            if self.storage_mode != "mongodb":
                raise RuntimeError("STORAGE_MODE must be 'mongodb' in production.")
            if "*" in self.cors_origin_list:
                raise RuntimeError("Wildcard CORS origins are forbidden in production.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance for dependency injection."""
    return Settings()
