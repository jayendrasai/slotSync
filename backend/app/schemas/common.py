"""Shared Pydantic schema helpers."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from pydantic import BaseModel


def serialize_id(value: Any) -> str:
    """Serialize ObjectId or arbitrary ID cleanly to string."""
    return str(value) if value is not None else ""


def to_object_id(raw_id: str) -> ObjectId | None:
    """Safely parse a string into an ObjectId, returning None if invalid."""
    try:
        return ObjectId(raw_id)
    except Exception:
        return None


class MessageResponse(BaseModel):
    """Simple confirmation envelope."""

    message: str
    data: dict[str, Any] = {}
