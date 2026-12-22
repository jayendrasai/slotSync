"""Unit tests for GradientBoostingRegressor training, accuracy, persistence, and latency."""

from __future__ import annotations

import time
from pathlib import Path

from app.ml.model_service import WaitTimeModelService


def test_ml_model_trains_saves_loads_and_meets_latency(tmp_path: Path) -> None:
    model_path = tmp_path / "wait_time_model.pkl"
    meta_path = tmp_path / "model_metadata.json"

    svc = WaitTimeModelService(model_path=str(model_path), metadata_path=str(meta_path), synthetic_samples=1500)
    svc.ensure_loaded()

    assert model_path.exists()
    assert meta_path.exists()
    assert svc.metadata["r2"] >= 0.85
    assert svc.metadata["mae"] < 8.0

    # Reload from disk and verify inference latency < 100 ms (NFR-02).
    reloaded = WaitTimeModelService(model_path=str(model_path), metadata_path=str(meta_path), synthetic_samples=1500)
    reloaded.ensure_loaded()

    assert reloaded.predict_wait_minutes(
        queue_length=0,
        active_officers=2,
        service_code="RTO-LR",
        avg_processing_duration=6.5,
        time_of_day_hour=11.0,
    ) == 0

    started = time.perf_counter()
    wait_one_officer = reloaded.predict_wait_minutes(
        queue_length=12,
        active_officers=1,
        service_code="RTO-LR",
        avg_processing_duration=6.5,
        time_of_day_hour=11.5,
    )
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    wait_three_officers = reloaded.predict_wait_minutes(
        queue_length=12,
        active_officers=3,
        service_code="RTO-LR",
        avg_processing_duration=6.5,
        time_of_day_hour=11.5,
    )

    assert elapsed_ms < 100.0
    assert wait_one_officer > wait_three_officers
    assert wait_three_officers >= 1
