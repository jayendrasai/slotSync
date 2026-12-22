"""In-process observability metrics registry exposing JSON and Prometheus text."""

from __future__ import annotations

import threading
from collections import defaultdict
from typing import Any


class MetricsRegistry:
    """Thread-safe lightweight metrics collector for HTTP, ML, Lock, and WebSockets."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._gauges: dict[str, float] = defaultdict(float)
        self._timings: dict[str, list[float]] = defaultdict(list)
        self._max_samples = 500

    def inc(self, name: str, value: int = 1) -> None:
        with self._lock:
            self._counters[name] += value

    def set_gauge(self, name: str, value: float) -> None:
        with self._lock:
            self._gauges[name] = float(value)

    def observe_ms(self, name: str, duration_ms: float) -> None:
        with self._lock:
            bucket = self._timings[name]
            bucket.append(round(float(duration_ms), 3))
            if len(bucket) > self._max_samples:
                del bucket[: len(bucket) - self._max_samples]

    def snapshot(self) -> dict[str, Any]:
        """Return aggregated metrics summary safe for JSON serialization."""
        with self._lock:
            timings_summary: dict[str, dict[str, float]] = {}
            for key, samples in self._timings.items():
                if not samples:
                    continue
                ordered = sorted(samples)
                p95_idx = min(len(ordered) - 1, int(0.95 * len(ordered)))
                timings_summary[key] = {
                    "count": len(ordered),
                    "avgMs": round(sum(ordered) / len(ordered), 2),
                    "p95Ms": round(ordered[p95_idx], 2),
                    "maxMs": round(ordered[-1], 2),
                }
            return {
                "counters": dict(sorted(self._counters.items())),
                "gauges": dict(sorted(self._gauges.items())),
                "timings": timings_summary,
            }


metrics = MetricsRegistry()
