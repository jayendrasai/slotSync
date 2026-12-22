"""Shared pytest-asyncio fixtures using isolated in-memory MongoDB (`mongomock-motor`)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import Settings
from app.main import build_container, create_app
from app.db.client import DatabaseManager
from app.ml.model_service import WaitTimeModelService
from scripts.seed import seed_database


@pytest.fixture(scope="session")
def test_ml_service(tmp_path_factory: pytest.TempPathFactory) -> WaitTimeModelService:
    """Train the GradientBoostingRegressor once per test session in a temp dir."""
    artifact_dir = tmp_path_factory.mktemp("ml_artifacts")
    ml = WaitTimeModelService(
        model_path=str(artifact_dir / "wait_time_model.pkl"),
        metadata_path=str(artifact_dir / "model_metadata.json"),
        synthetic_samples=1200,
    )
    ml.ensure_loaded()
    return ml


@pytest_asyncio.fixture
async def test_app(test_ml_service: WaitTimeModelService):
    """Create a fresh isolated FastAPI app with seeded mongomock-motor DB."""
    settings = Settings(
        env="testing",
        storage_mode="memory",
        mongodb_db="slotsync_test",
        auto_create_indexes=False,
        jwt_secret="test-secret-key-for-pytest-suite-min-32-chars!!",
        enable_otp_debug=True,
        enable_demo_mode=True,
        allow_grace_override=True,
        booking_batch_window_ms=80,
        no_show_grace_seconds=300,
    )
    app = create_app(settings_override=settings)
    db_manager = DatabaseManager(settings)
    await db_manager.connect()
    seed_meta = await seed_database(db_manager.db, settings, include_scenario_3_bookings=False)
    app.state.container = build_container(settings, db_manager, test_ml_service)
    app.state.seed_meta = seed_meta
    yield app
    await app.state.container.priority_lock.shutdown()
    await db_manager.close()


@pytest_asyncio.fixture
async def scenario3_app(test_ml_service: WaitTimeModelService):
    """Fresh app seeded with 22 RTO License Renewal bookings in 11:00-12:30 & 6 in 13:30-15:00."""
    settings = Settings(
        env="testing",
        storage_mode="memory",
        mongodb_db="slotsync_s3_test",
        auto_create_indexes=False,
        jwt_secret="test-secret-key-for-pytest-suite-min-32-chars!!",
        enable_otp_debug=True,
        enable_demo_mode=True,
        allow_grace_override=True,
        booking_batch_window_ms=60,
        no_show_grace_seconds=300,
    )
    app = create_app(settings_override=settings)
    db_manager = DatabaseManager(settings)
    await db_manager.connect()
    seed_meta = await seed_database(db_manager.db, settings, include_scenario_3_bookings=True)
    app.state.container = build_container(settings, db_manager, test_ml_service)
    app.state.seed_meta = seed_meta
    yield app
    await app.state.container.priority_lock.shutdown()
    await db_manager.close()


@pytest_asyncio.fixture
async def client(test_app) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def login_as(client: AsyncClient, role: str, identifier: str, password: str = "Password@123") -> dict:
    if role == "citizen":
        resp = await client.post("/api/v1/auth/citizen/login", json={"phone": identifier, "password": password})
    elif role == "officer":
        resp = await client.post("/api/v1/auth/officer/login", json={"employeeId": identifier, "password": password})
    else:
        resp = await client.post("/api/v1/auth/admin/login", json={"identifier": identifier, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()
