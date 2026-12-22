"""Per-slot async batch priority lock enforcing race-condition tie-breaking.

Ordering key for concurrent booking clicks arriving in the same coalescing batch:
    (priority_tier ASC, request_timestamp ASC, sequence_number ASC)

Once a booking is confirmed, its queue position is NEVER degraded by later bookings.
"""

from __future__ import annotations

import asyncio
import itertools
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.logging import get_logger
from app.core.metrics import metrics
from app.core.security import utc_now

logger = get_logger("slotsync.priority_lock")


@dataclass
class _PendingBookingTask:
    priority_tier: int
    request_ts: datetime
    seq: int
    handler: Callable[[], Awaitable[Any]]
    future: asyncio.Future[Any] = field(default_factory=lambda: asyncio.get_running_loop().create_future())


class _SlotBatchState:
    def __init__(self) -> None:
        self.pending: list[_PendingBookingTask] = []
        self.draining: bool = False
        self.lock: asyncio.Lock = asyncio.Lock()


class PriorityBookingCoordinator:
    """Coalesces simultaneous requests per slot and drains them in strict priority order."""

    def __init__(self, batch_window_ms: int = 100) -> None:
        self._batch_window_s = max(0.0, batch_window_ms / 1000.0)
        self._seq_counter = itertools.count()
        self._registry_lock = asyncio.Lock()
        self._slots: dict[str, _SlotBatchState] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    async def shutdown(self) -> None:
        """Cancel and await any lingering background drain tasks on app shutdown."""
        pending_tasks = list(self._tasks)
        for task in pending_tasks:
            task.cancel()
        if pending_tasks:
            await asyncio.gather(*pending_tasks, return_exceptions=True)
        self._tasks.clear()

    async def _get_state(self, slot_key: str) -> _SlotBatchState:
        async with self._registry_lock:
            state = self._slots.get(slot_key)
            if state is None:
                state = _SlotBatchState()
                self._slots[slot_key] = state
            return state

    async def execute(
        self,
        *,
        slot_key: str,
        priority_tier: int,
        handler: Callable[[], Awaitable[Any]],
        request_ts: datetime | None = None,
    ) -> Any:
        """Enqueue a booking mutation under the slot priority batch lock and await result."""
        enqueued_perf = time.perf_counter()
        state = await self._get_state(slot_key)
        task = _PendingBookingTask(
            priority_tier=priority_tier,
            request_ts=request_ts or utc_now(),
            seq=next(self._seq_counter),
            handler=handler,
        )

        should_start_drain = False
        async with state.lock:
            state.pending.append(task)
            if not state.draining:
                state.draining = True
                should_start_drain = True

        if should_start_drain:
            drain_task = asyncio.create_task(self._drain_loop(slot_key, state))
            self._tasks.add(drain_task)
            drain_task.add_done_callback(self._tasks.discard)

        result = await task.future
        metrics.observe_ms("booking_lock_wait_ms", (time.perf_counter() - enqueued_perf) * 1000.0)
        return result

    async def _drain_loop(self, slot_key: str, state: _SlotBatchState) -> None:
        """Wait briefly for concurrent burst arrivals, sort by priority, and process serially."""
        try:
            while True:
                if self._batch_window_s > 0:
                    await asyncio.sleep(self._batch_window_s)

                async with state.lock:
                    if not state.pending:
                        state.draining = False
                        return
                    batch = state.pending
                    state.pending = []

                batch.sort(key=lambda item: (item.priority_tier, item.request_ts, item.seq))
                metrics.inc("booking_lock_batches_total")
                metrics.observe_ms("booking_lock_batch_size", float(len(batch)))

                if len(batch) > 1:
                    logger.info(
                        "priority_batch_sorted",
                        extra={
                            "slot_key": slot_key,
                            "batch_size": len(batch),
                            "tiers": [item.priority_tier for item in batch],
                        },
                    )

                for item in batch:
                    if item.future.cancelled():
                        continue
                    try:
                        value = await item.handler()
                        if not item.future.done():
                            item.future.set_result(value)
                    except Exception as exc:
                        if not item.future.done():
                            item.future.set_exception(exc)
        except Exception as exc:
            logger.exception("priority_batch_drain_error", extra={"slot_key": slot_key, "error": str(exc)})
            async with state.lock:
                remaining = state.pending
                state.pending = []
                state.draining = False
            for item in remaining:
                if not item.future.done():
                    item.future.set_exception(exc)
