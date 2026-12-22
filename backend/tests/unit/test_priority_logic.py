"""Unit tests for priority tier classification and batch tie-breaking coordinator."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from app.core.constants import PriorityTier, compute_priority_tier
from app.services.priority_queue import PriorityBookingCoordinator


def test_priority_tier_rules() -> None:
    assert compute_priority_tier(25, True) == (PriorityTier.DIFFERENTLY_ABLED.value, "differently_abled")
    assert compute_priority_tier(70, True) == (PriorityTier.DIFFERENTLY_ABLED.value, "differently_abled")
    assert compute_priority_tier(60, False) == (PriorityTier.SENIOR_CITIZEN.value, "senior_citizen")
    assert compute_priority_tier(59, False) == (PriorityTier.STANDARD.value, "standard")
    assert compute_priority_tier(None, False) == (PriorityTier.STANDARD.value, "standard")


@pytest.mark.asyncio
async def test_priority_batch_orders_concurrent_requests() -> None:
    coord = PriorityBookingCoordinator(batch_window_ms=80)
    processed_order: list[str] = []
    same_ts = datetime(2026, 12, 5, 4, 30, 0, tzinfo=timezone.utc)

    async def make_handler(label: str):
        async def _run():
            processed_order.append(label)
            return label

        return _run

    h_std = await make_handler("standard")
    h_snr = await make_handler("senior")
    h_dis = await make_handler("disabled")

    await asyncio.gather(
        coord.execute(slot_key="KKD:LR:2026-12-05:11:00-12:30", priority_tier=3, request_ts=same_ts, handler=h_std),
        coord.execute(slot_key="KKD:LR:2026-12-05:11:00-12:30", priority_tier=2, request_ts=same_ts, handler=h_snr),
        coord.execute(slot_key="KKD:LR:2026-12-05:11:00-12:30", priority_tier=1, request_ts=same_ts, handler=h_dis),
    )

    assert processed_order == ["disabled", "senior", "standard"]
