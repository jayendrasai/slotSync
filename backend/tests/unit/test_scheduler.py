"""Unit tests for adaptive cost optimizer (`k*`) and virtual fill distribution."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.db.client import DatabaseManager
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService
from app.services.scheduler_service import AdaptiveSchedulerService
from app.ws.manager import ConnectionManager
from scripts.seed import seed_database


@pytest.mark.asyncio
async def test_adaptive_scheduler_prefers_low_wait_same_day_slot(test_ml_service) -> None:
    settings = Settings(env="testing", storage_mode="memory", jwt_secret="scheduler-test-secret-key-min-32-chars!")
    mgr = DatabaseManager(settings)
    await mgr.connect()
    try:
        meta = await seed_database(mgr.db, settings, include_scenario_3_bookings=True)
        scheduler = AdaptiveSchedulerService(
            mgr.db,
            settings,
            test_ml_service,
            NotificationService(ConnectionManager()),
            AuditService(mgr.db),
        )
        svc = await mgr.db.services.find_one({"_id": meta["serviceIds"][("KKD", "RTO-LR")]})
        suggestion = await scheduler.find_optimal_slot(
            location_id=meta["locationIds"]["KKD"],
            service=svc,
            preferred_date=meta["today"],
            preferred_slot_period="11:00-12:30",
            exclude_slot=(meta["today"], "11:00-12:30"),
            allow_past_check=False,
        )
        assert suggestion is not None
        assert suggestion["date"] == meta["today"]
        assert suggestion["slotPeriod"] != "12:30-13:30"
        assert suggestion["slotPeriod"] != "11:00-12:30"
        assert suggestion["seatsLeft"] > 0
    finally:
        await mgr.close()
