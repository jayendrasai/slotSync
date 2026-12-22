"""Synthetic historical queue dataset generator for Indian government offices."""

from __future__ import annotations

import numpy as np

from app.core.constants import SERVICE_TYPE_ENCODING

# Realistic baseline processing minutes keyed by service_type_encoded.
_SERVICE_BASE_DURATION: dict[int, float] = {
    0: 6.5,   # RTO-LR License Renewal
    1: 11.0,  # RTO-VR Vehicle Registration
    2: 4.0,   # RTO-PC Pollution Certificate
    3: 6.0,   # RTO-NP Number Plate & Insurance
    4: 15.0,  # BNK-LN Loan
    5: 8.0,   # BNK-SC Schemes
    6: 7.5,   # BNK-AU Account Updates
    7: 5.5,   # BNK-KY KYC
    8: 18.0,  # REV-LD Land Registration
    9: 6.5,   # REV-IC Income Certificate
    10: 7.0,  # PST-BA Bank Account Updates
    11: 8.5,  # PST-SC Schemes
    12: 9.0,  # MUN-PT Property Tax Assessment
    13: 7.5,  # MUN-BD Birth & Death Certificate
    14: 10.5, # MUN-TL Trade License
    15: 9.5,  # ELC-MU Meter Updation
    16: 13.0, # ELC-SL Service Line Change
}


def generate_synthetic_queue_dataset(
    n_samples: int = 3000,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """Generate synthetic historical queue samples mimicking Indian govt office dynamics.

    Feature order:
        [queue_length, active_officers, service_type_encoded, avg_processing_duration, time_of_day_hour]

    Returns:
        X: shape (n_samples, 5)
        y: shape (n_samples,) — wait time in minutes
    """
    rng = np.random.default_rng(seed)
    n_services = len(SERVICE_TYPE_ENCODING)

    queue_length = rng.integers(0, 36, size=n_samples).astype(np.float64)
    active_officers = rng.integers(1, 5, size=n_samples).astype(np.float64)
    service_type_encoded = rng.integers(0, n_services, size=n_samples).astype(np.float64)

    # Realistic variation around each service's average processing duration.
    base_durations = np.array([_SERVICE_BASE_DURATION[int(idx)] for idx in service_type_encoded], dtype=np.float64)
    avg_processing_duration = np.clip(
        base_durations * rng.normal(1.0, 0.14, size=n_samples),
        2.5,
        28.0,
    )

    # Valid office slot hours excluding lunch break (12:30-13:30).
    morning_hours = rng.uniform(9.5, 12.45, size=n_samples // 2)
    afternoon_hours = rng.uniform(13.5, 16.45, size=n_samples - n_samples // 2)
    time_of_day_hour = np.concatenate([morning_hours, afternoon_hours])
    rng.shuffle(time_of_day_hour)

    # Core queueing dynamics: parallel counter throughput + congestion multipliers.
    rush_morning = np.exp(-0.5 * ((time_of_day_hour - 11.2) / 0.9) ** 2)
    rush_afternoon = np.exp(-0.5 * ((time_of_day_hour - 14.3) / 0.85) ** 2)
    peak_factor = 1.0 + 0.18 * rush_morning + 0.14 * rush_afternoon

    # Small document verification / counter handoff overhead per citizen.
    handoff_overhead = 0.8 + 0.04 * (service_type_encoded % 5)

    # Expected wait (minutes) for a citizen joining behind `queue_length` people.
    effective_servers = np.maximum(1.0, active_officers)
    parallel_wait = (queue_length * (avg_processing_duration + handoff_overhead)) / effective_servers
    non_linear_pressure = np.where(
        queue_length > 10 * effective_servers,
        0.18 * (queue_length - 10 * effective_servers) * (avg_processing_duration / 6.0),
        0.0,
    )
    noise = rng.normal(0.0, np.maximum(0.6, 0.05 * parallel_wait), size=n_samples)

    y = np.where(queue_length == 0, 0.0, np.clip((parallel_wait + non_linear_pressure) * peak_factor + noise, 1.0, 240.0))

    X = np.column_stack(
        [
            queue_length,
            active_officers,
            service_type_encoded,
            avg_processing_duration,
            time_of_day_hour,
        ]
    )
    return X, y
