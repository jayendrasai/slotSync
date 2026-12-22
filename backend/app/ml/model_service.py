"""Scikit-learn Gradient Boosting wait-time predictor with auto-training and metrics."""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

from app.core.constants import SERVICE_TYPE_ENCODING
from app.core.logging import get_logger
from app.core.metrics import metrics
from app.ml.synthetic_data import generate_synthetic_queue_dataset

logger = get_logger("slotsync.ml")

FEATURE_NAMES: tuple[str, ...] = (
    "queue_length",
    "active_officers",
    "service_type_encoded",
    "avg_processing_duration",
    "time_of_day_hour",
)


class WaitTimeModelService:
    """Loads or trains a `GradientBoostingRegressor` predicting queue wait times (minutes)."""

    def __init__(
        self,
        model_path: str = "app/ml/artifacts/wait_time_model.pkl",
        metadata_path: str = "app/ml/artifacts/model_metadata.json",
        synthetic_samples: int = 3000,
    ) -> None:
        self.model_path = Path(model_path)
        self.metadata_path = Path(metadata_path)
        self.synthetic_samples = synthetic_samples
        self._model: GradientBoostingRegressor | None = None
        self._metadata: dict[str, Any] = {}

    @property
    def is_ready(self) -> bool:
        """Whether a trained model artifact is currently loaded in memory."""
        return self._model is not None

    @property
    def metadata(self) -> dict[str, Any]:
        """Return evaluation metrics and training provenance."""
        return dict(self._metadata)

    def ensure_loaded(self) -> None:
        """Load persisted `.pkl` model if valid, otherwise train and persist automatically."""
        if self.model_path.exists():
            try:
                loaded = joblib.load(self.model_path)
                if not hasattr(loaded, "predict"):
                    raise ValueError("Loaded artifact lacks a predict() method.")
                self._model = loaded
                if self.metadata_path.exists():
                    self._metadata = json.loads(self.metadata_path.read_text(encoding="utf-8"))
                else:
                    self._metadata = {"status": "loaded_without_metadata", "modelPath": str(self.model_path)}
                logger.info("ml_model_loaded", extra={"path": str(self.model_path), "r2": self._metadata.get("r2")})
                return
            except Exception as exc:
                logger.warning("ml_model_load_failed_retraining", extra={"error": str(exc)})

        self.train_and_persist()

    def train_and_persist(
        self,
        historical_records: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Train GradientBoostingRegressor on synthetic baseline blended with real booking logs."""
        started = time.perf_counter()
        X_syn, y_syn = generate_synthetic_queue_dataset(n_samples=self.synthetic_samples)

        real_count = 0
        if historical_records:
            real_features: list[list[float]] = []
            real_targets: list[float] = []
            for rec in historical_records:
                wait_min = rec.get("actualWaitMinutes")
                if wait_min is None or wait_min < 0 or wait_min > 240:
                    continue
                real_features.append(
                    [
                        float(max(0, rec.get("queueLength", 0))),
                        float(max(1, rec.get("activeOfficers", 1))),
                        float(SERVICE_TYPE_ENCODING.get(str(rec.get("serviceCode", "RTO-LR")), 0)),
                        float(max(1.0, rec.get("avgProcessingDuration", 6.5))),
                        float(rec.get("timeOfDayHour", 11.0)),
                    ]
                )
                real_targets.append(float(wait_min))
            if real_features:
                # Upweight real office observations modestly so model adapts smoothly.
                X_real = np.repeat(np.array(real_features, dtype=np.float64), repeats=2, axis=0)
                y_real = np.repeat(np.array(real_targets, dtype=np.float64), repeats=2, axis=0)
                X = np.vstack([X_syn, X_real])
                y = np.concatenate([y_syn, y_real])
                real_count = len(real_features)
            else:
                X, y = X_syn, y_syn
        else:
            X, y = X_syn, y_syn

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        model = GradientBoostingRegressor(
            n_estimators=180,
            learning_rate=0.07,
            max_depth=4,
            min_samples_leaf=8,
            subsample=0.85,
            random_state=42,
        )
        model.fit(X_train, y_train)

        preds = model.predict(X_test)
        mae = float(mean_absolute_error(y_test, preds))
        rmse = float(math.sqrt(mean_squared_error(y_test, preds)))
        r2 = float(r2_score(y_test, preds))
        train_ms = (time.perf_counter() - started) * 1000.0

        importances = {
            name: round(float(score), 4)
            for name, score in zip(FEATURE_NAMES, model.feature_importances_, strict=True)
        }

        metadata: dict[str, Any] = {
            "algorithm": "GradientBoostingRegressor",
            "features": list(FEATURE_NAMES),
            "mae": round(mae, 3),
            "rmse": round(rmse, 3),
            "r2": round(r2, 4),
            "syntheticSamples": int(self.synthetic_samples),
            "historicalSamples": int(real_count),
            "totalTrainingSamples": int(len(X_train)),
            "testSamples": int(len(X_test)),
            "featureImportances": importances,
            "trainedAt": datetime.now(timezone.utc).isoformat(),
            "trainDurationMs": round(train_ms, 2),
        }

        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        self.metadata_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, self.model_path)
        self.metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

        self._model = model
        self._metadata = metadata
        metrics.inc("ml_model_trains_total")
        metrics.observe_ms("ml_train_duration_ms", train_ms)
        logger.info("ml_model_trained", extra={"mae": metadata["mae"], "rmse": metadata["rmse"], "r2": metadata["r2"]})
        return metadata

    def encode_service(self, service_code: str) -> int:
        """Encode a service code to its stable numeric feature ID."""
        return SERVICE_TYPE_ENCODING.get(service_code, 0)

    def predict_wait_minutes(
        self,
        *,
        queue_length: int,
        active_officers: int,
        service_code: str,
        avg_processing_duration: float,
        time_of_day_hour: float,
    ) -> int:
        """Predict rounded non-negative wait time in minutes for a single queue state."""
        if queue_length <= 0:
            return 0
        results = self.predict_batch(
            [
                {
                    "queue_length": queue_length,
                    "active_officers": active_officers,
                    "service_code": service_code,
                    "avg_processing_duration": avg_processing_duration,
                    "time_of_day_hour": time_of_day_hour,
                }
            ]
        )
        return results[0]

    def predict_batch(self, items: list[dict[str, Any]]) -> list[int]:
        """Predict wait times for multiple queue states in a single vectorized call."""
        if not items:
            return []
        if self._model is None:
            self.ensure_loaded()
        assert self._model is not None

        started = time.perf_counter()
        matrix = np.array(
            [
                [
                    float(max(0, item["queue_length"])),
                    float(max(1, item["active_officers"])),
                    float(self.encode_service(str(item["service_code"]))),
                    float(max(1.0, item["avg_processing_duration"])),
                    float(item["time_of_day_hour"]),
                ]
                for item in items
            ],
            dtype=np.float64,
        )
        raw_preds = self._model.predict(matrix)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        metrics.inc("ml_predictions_total", len(items))
        metrics.observe_ms("ml_inference_ms", elapsed_ms)

        output: list[int] = []
        for item, pred in zip(items, raw_preds, strict=True):
            if int(item["queue_length"]) <= 0:
                output.append(0)
            else:
                output.append(max(1, int(round(float(pred)))))
        return output
