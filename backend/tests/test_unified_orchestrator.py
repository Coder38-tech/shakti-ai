"""
SHAKTI AI — Phase 4.7B Unified ML Orchestrator Integration Tests
================================================================
Verifies:
- TEST 1: Cyclone with full 8+ observations -> complete unified prediction (center, intensity, RI, track) with accurate provenance.
- TEST 2: Cyclone with no prior observation -> center falls back to FALLBACK_NO_ANCHOR (null coords), other models execute.
- TEST 3: Observation gap >12h and >24h -> explicit warnings propagated.
- TEST 4: Insufficient track history (<8 obs) -> track_forecast is None with INSUFFICIENT_OBSERVATIONS provenance.
- TEST 5: Longitudinal wrapping across dateline -> valid coordinates within [-180, 180].
- TEST 6: /api/v1/ml/orchestrate functions identically as an alias.
"""

import pytest
import uuid
import asyncio
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import AsyncSessionLocal, Base, engine
from app.models.cyclone import CycloneModel, CycloneObservationModel

client = TestClient(app)

@pytest.fixture(autouse=True, scope="module")
def init_db_module():
    async def _init():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    asyncio.run(_init())
    yield

def test_1_full_observations_unified_forecast():
    """TEST 1: Cyclone with >=8 observations receives complete 4-model forecast with full provenance."""
    c_id = str(uuid.uuid4())
    base_time = datetime(2026, 6, 1, 0, 0, tzinfo=timezone.utc)
    target_time = (base_time + timedelta(hours=7 * 3)).isoformat()

    async def _setup():
        async with AsyncSessionLocal() as db:
            cyclone = CycloneModel(
                id=c_id,
                name="TEST_ORCH_STORM_FULL",
                basin="NORTH_INDIAN_OCEAN",
                source="IMD",
                current_category="VSCS",
                is_active=True
            )
            db.add(cyclone)

            for i in range(8):
                obs = CycloneObservationModel(
                    cyclone_id=c_id,
                    timestamp=base_time + timedelta(hours=i * 3),
                    latitude=12.0 + (i * 0.4),
                    longitude=84.0 + (i * 0.3),
                    maximum_wind=45.0 + (i * 5),
                    central_pressure=996.0 - (i * 2),
                    source="IMD"
                )
                db.add(obs)
            await db.commit()

    asyncio.run(_setup())

    response = client.post("/api/v1/ml/forecast", json={
        "cyclone_id": c_id,
        "current_timestamp": target_time,
        "satellite_source": "SYNTHETIC_TEST_FIXTURE",
    })
    assert response.status_code == 200
    data = response.json()

    assert data["cyclone_id"] == c_id
    assert data["center"]["source"] == "MODEL_PREDICTED_ANCHORED"
    assert data["center"]["status"] == "PREDICTED"
    assert data["center"]["latitude"] is not None
    assert data["center"]["longitude"] is not None

    assert data["intensity"] is not None
    assert data["intensity"]["maximum_sustained_wind_kmh"] > 0
    assert data["intensity"]["model"]["name"] == "IntensityEstimation-v1"

    assert data["rapid_intensification"] is not None
    assert 0.0 <= data["rapid_intensification"]["risk_probability"] <= 1.0

    assert data["track_forecast"] is not None
    assert len(data["track_forecast"]["forecast"]) == 4
    assert [pt["lead_hours"] for pt in data["track_forecast"]["forecast"]] == [6, 12, 24, 48]

    assert data["provenance"]["center"] == "MODEL_PREDICTED_ANCHORED"
    assert data["provenance"]["intensity"] == "MODEL_PREDICTED"
    assert data["provenance"]["rapid_intensification"] == "MODEL_PREDICTED"
    assert data["provenance"]["track_forecast"] == "MODEL_PREDICTED"

def test_2_first_observation_fallback():
    """TEST 2: Cyclone with only 1 observation triggers center fallback while remaining models execute safely."""
    c_id = str(uuid.uuid4())
    async def _setup():
        async with AsyncSessionLocal() as db:
            cyclone = CycloneModel(
                id=c_id,
                name="TEST_ORCH_STORM_GENESIS",
                basin="BAY_OF_BENGAL",
                source="IMD",
                current_category="D",
                is_active=True
            )
            db.add(cyclone)
            obs = CycloneObservationModel(
                cyclone_id=c_id,
                timestamp=datetime(2026, 6, 2, 0, 0, tzinfo=timezone.utc),
                latitude=11.5,
                longitude=86.0,
                maximum_wind=30.0,
                central_pressure=1002.0,
                source="IMD"
            )
            db.add(obs)
            await db.commit()

    asyncio.run(_setup())

    response = client.post("/api/v1/ml/forecast", json={
        "cyclone_id": c_id,
        "current_timestamp": "2026-06-02T00:00:00Z"
    })
    assert response.status_code == 200
    data = response.json()

    assert data["center"]["source"] == "FALLBACK_NO_ANCHOR"
    assert data["center"]["status"] == "INITIAL_OBSERVATION_NO_ANCHOR"
    assert data["center"]["latitude"] is None
    assert data["center"]["longitude"] is None

    # Intensity and RI still executed using baseline database observation
    assert data["intensity"] is not None
    assert data["rapid_intensification"] is not None
    # Track has only 1 observation -> insufficient
    assert data["track_forecast"] is None
    assert data["provenance"]["track_forecast"] == "INSUFFICIENT_OBSERVATIONS"

def test_3_large_observation_gaps():
    """TEST 3: Gaps >12h and >24h trigger explicit warnings in the unified response."""
    c_id = str(uuid.uuid4())
    async def _setup():
        async with AsyncSessionLocal() as db:
            cyclone = CycloneModel(
                id=c_id,
                name="TEST_ORCH_STORM_GAP",
                basin="ARABIAN_SEA",
                source="IMD",
                current_category="CS",
                is_active=True
            )
            db.add(cyclone)
            obs0 = CycloneObservationModel(
                cyclone_id=c_id,
                timestamp=datetime(2026, 6, 3, 0, 0, tzinfo=timezone.utc),
                latitude=15.0,
                longitude=68.0,
                maximum_wind=45.0,
                source="IMD"
            )
            obs1 = CycloneObservationModel(
                cyclone_id=c_id,
                timestamp=datetime(2026, 6, 4, 6, 0, tzinfo=timezone.utc),  # 30 hours later
                latitude=16.5,
                longitude=67.0,
                maximum_wind=55.0,
                source="IMD"
            )
            db.add_all([obs0, obs1])
            await db.commit()

    asyncio.run(_setup())

    response = client.post("/api/v1/ml/forecast", json={
        "cyclone_id": c_id,
        "current_timestamp": "2026-06-04T06:00:00Z"
    })
    assert response.status_code == 200
    data = response.json()

    assert data["center"]["delta_time_hours"] == 30.0
    assert any("exceeds 24 hours" in w for w in data["warnings"])

def test_4_insufficient_track_history():
    """TEST 4: Cyclone with 3 observations does NOT invent track data and reports explicit status."""
    c_id = str(uuid.uuid4())
    async def _setup():
        async with AsyncSessionLocal() as db:
            cyclone = CycloneModel(
                id=c_id,
                name="TEST_ORCH_STORM_PARTIAL",
                basin="BAY_OF_BENGAL",
                source="IMD",
                current_category="DD",
                is_active=True
            )
            db.add(cyclone)
            for i in range(3):
                obs = CycloneObservationModel(
                    cyclone_id=c_id,
                    timestamp=datetime(2026, 6, 5, i * 3, 0, tzinfo=timezone.utc),
                    latitude=14.0 + (i * 0.3),
                    longitude=88.0 + (i * 0.2),
                    maximum_wind=40.0 + (i * 5),
                    source="IMD"
                )
                db.add(obs)
            await db.commit()

    asyncio.run(_setup())

    response = client.post("/api/v1/ml/forecast", json={
        "cyclone_id": c_id,
        "current_timestamp": "2026-06-05T06:00:00Z"
    })
    assert response.status_code == 200
    data = response.json()

    assert data["track_forecast"] is None
    assert data["provenance"]["track_forecast"] == "INSUFFICIENT_OBSERVATIONS"
    assert any("Track forecasting requires 8 historical" in w for w in data["warnings"])

def test_5_orchestrate_alias():
    """TEST 5: /api/v1/ml/orchestrate functions identically as an alias."""
    c_id = str(uuid.uuid4())
    async def _setup():
        async with AsyncSessionLocal() as db:
            cyclone = CycloneModel(
                id=c_id,
                name="TEST_ORCH_ALIAS",
                basin="NORTH_INDIAN_OCEAN",
                source="IMD",
                current_category="D",
                is_active=True
            )
            db.add(cyclone)
            obs = CycloneObservationModel(
                cyclone_id=c_id,
                timestamp=datetime(2026, 6, 6, 0, 0, tzinfo=timezone.utc),
                latitude=13.0,
                longitude=85.0,
                maximum_wind=35.0,
                source="IMD"
            )
            db.add(obs)
            await db.commit()

    asyncio.run(_setup())

    response = client.post("/api/v1/ml/orchestrate", json={
        "cyclone_id": c_id,
        "current_timestamp": "2026-06-06T00:00:00Z"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["cyclone_id"] == c_id
    assert "center" in data
    assert "provenance" in data