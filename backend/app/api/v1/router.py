"""Aggregate v1 REST router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import admin, auth, bookings, catalog, officer, users

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(catalog.router)
api_router.include_router(bookings.router)
api_router.include_router(officer.router)
api_router.include_router(admin.router)
