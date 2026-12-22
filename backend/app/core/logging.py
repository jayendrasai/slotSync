"""Structured JSON logging with correlation ID propagation and secret redaction."""

from __future__ import annotations

import contextvars
import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")

_REDACTED_KEYS = frozenset(
    {
        "password",
        "passwordhash",
        "password_hash",
        "confirmpassword",
        "newpassword",
        "currentpassword",
        "otp",
        "token",
        "accesstoken",
        "access_token",
        "authorization",
        "jwt",
        "secret",
    }
)


def scrub_sensitive(data: Any) -> Any:
    """Recursively redact sensitive keys before writing logs or audit records."""
    if isinstance(data, dict):
        cleaned: dict[str, Any] = {}
        for key, value in data.items():
            if str(key).lower() in _REDACTED_KEYS:
                cleaned[key] = "[REDACTED]"
            else:
                cleaned[key] = scrub_sensitive(value)
        return cleaned
    if isinstance(data, list):
        return [scrub_sensitive(item) for item in data]
    return data


class JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line structured JSON objects."""

    _RESERVED_ATTRS = frozenset(
        {
            "args",
            "asctime",
            "created",
            "exc_info",
            "exc_text",
            "filename",
            "funcName",
            "levelname",
            "levelno",
            "lineno",
            "module",
            "msecs",
            "message",
            "msg",
            "name",
            "pathname",
            "process",
            "processName",
            "relativeCreated",
            "stack_info",
            "thread",
            "threadName",
            "taskName",
        }
    )

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
            "requestId": request_id_ctx.get(),
        }
        for key, value in record.__dict__.items():
            if key not in self._RESERVED_ATTRS:
                payload[key] = scrub_sensitive(value)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger for structured JSON output to stdout."""
    root = logging.getLogger()
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter())
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Return a named structured logger."""
    return logging.getLogger(name)
