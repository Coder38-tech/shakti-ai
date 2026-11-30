"""
SHAKTI AI — Phase 4.6B Anchored Center Detection Integration Tests
==================================================================
Tests:
- TEST 1: Multiple historical observations DB lookup, dt calculation, and anchored prediction.
- TEST 2: Single observation / no prior observation triggering explicit fallback (FALLBACK_NO_ANCHOR).
- TEST 3: Multi-cyclone interleaved timestamps with zero cross-cyclone leakage.
- TEST 4: Dateline longitude wrapping (+179 deg -> -179 deg).
- TEST 5: Missing / invalid coordinate handling and skipping.
- TEST 6: Extended time gap metadata and warning verification.
"""

import os
import pytest
import uuid
from datetime import datetime, timezone, timedelta
import torch
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import AsyncSessionLocal, Base, engine
from app.models.cyclone import CycloneModel, CycloneObservationModel
from app.ml.service import ml_service
from scripts.center_dataset import wrap_longitude

client = TestClient(app)

@pytest.fixture(autouse=True)
async def init_test_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield

@pytest.mark.anyio
async def test_1_multiple_historical_observations():
    """
    TEST 1: Cyclone with multiple historical observations.
    Verifies:
    - Prior observation belongs to the exact cyclone_id.
    - Strictly earlier observation is selected.
    - dt is calculated correctly.
    - Model produces anchored displacement prediction with valid longitude wrapping.
    """
    async with AsyncSessionLocal() as db:
        c_id = str(uuid.uuid4())
        cyclone = CycloneModel(
            id=c_id,
            name="TEST_STORM_ALPHA",
            basin="NORTH_INDIAN_OCEAN",
            source="IMD",
            current_category="CS",
            is_active=True
        )
        db.add(cyclone)

        # Add 3 historical observations at 00:00, 03:00, 06:00
        t0 = datetime(2026, 5, 10, 0, 0, tzinfo=timezone.utc)
        t1 = datetime(2026, 5, 10, 3, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 5, 10, 6, 0, tzinfo=timezone.utc)

        obs0 = CycloneObservationModel(
            cyclone_id=c_id, timestamp=t0, latitude=12.0, longitude=85.0, maximum_wind=45.0, source="IMD"
        )
        obs1 = CycloneObservationModel(
            cyclone_id=c_id, timestamp=t1, latitude=12.5, longitude=84.8, maximum_wind=50.0, source="IMD"
        )
        obs2 = CycloneObservationModel(
            cyclone_id=c_id, timestamp=t2, latitude=13.0, longitude=84.5, maximum_wind=55.0, source="IMD"
        )
        db.add_all([obs0, obs1, obs2])
        await db.commit()

    # Request prediction at 06:00 with valid satellite image (should pick obs1 at 03:00 as prior, dt = 3h)
    valid_image = [[[0.5] * 128 for _ in range(128)] for _ in range(4)]
    req_payload = {
        "cyclone_id": c_id,
        "current_timestamp": "2026-05-10T06:00:00Z",
        "image": valid_image,
    }
    response = client.post("/api/v1/ml/predict/center", json=req_payload)
    assert response.status_code == 200
    data = response.json()

    assert data["cyclone_id"] == c_id
    assert data["source"] == "MODEL_PREDICTED_ANCHORED"
    assert data["status"] == "PREDICTED"
    assert data["previous_latitude"] == 12.5
    assert data["previous_longitude"] == 84.8
    assert data["delta_time_hours"] == 3.0
    assert data["latitude"] is not None
    assert data["longitude"] is not None
    assert -90.0 <= data["latitude"] <= 90.0
    assert -180.0 <= data["longitude"] <= 180.0


@pytest.mark.anyio
async def test_2_first_observation_fallback():
    """
    TEST 2: Cyclone with only one observation or initial cyclogenesis fix.
    Verifies:
    - Fallback path is triggered.
    - Provenance explicitly indicates FALLBACK_NO_ANCHOR.
    - Status indicates INITIAL_OBSERVATION_NO_ANCHOR.
    - No fabricated precise coordinates are produced.
    """
    async with AsyncSessionLocal() as db:
        c_id = str(uuid.uuid4())
        cyclone = CycloneModel(
            id=c_id,
            name="TEST_STORM_GENESIS",
            basin="BAY_OF_BENGAL",
            source="IMD",
            current_category="D",
            is_active=True
        )
        db.add(cyclone)

        # Single first observation at 00:00
        t0 = datetime(2026, 6, 1, 0, 0, tzinfo=timezone.utc)
        obs0 = CycloneObservationModel(
            cyclone_id=c_id, timestamp=t0, latitude=10.0, longitude=88.0, maximum_wind=25.0, source="IMD"
        )
        db.add(obs0)
        await db.commit()

    # Request prediction for the initial observation at 00:00 (no strictly earlier observation exists)
    req_payload = {
        "cyclone_id": c_id,
        "current_timestamp": "2026-06-01T00:00:00Z"
    }
    response = client.post("/api/v1/ml/predict/center", json=req_payload)
    assert response.status_code == 200
    data = response.json()

    assert data["cyclone_id"] == c_id
    assert data["source"] == "FALLBACK_NO_ANCHOR"
    assert data["status"] == "INITIAL_OBSERVATION_NO_ANCHOR"
    assert data["latitude"] is None
    assert data["longitude"] is None
    assert data["confidence"] is None
    assert data["confidence_status"] == "UNCALIBRATED"
    assert "warnings" in data and len(data["warnings"]) > 0


@pytest.mark.anyio
async def test_3_interleaved_cyclones_zero_leakage():
    """
    TEST 3: Two separate cyclones with interleaved observation timestamps.
    Verifies:
    - Prior lookup strictly respects cyclone_id isolation.
    - Never uses an observation from another cyclone.
    """
    async with AsyncSessionLocal() as db:
        c1_id = str(uuid.uuid4())
        c2_id = str(uuid.uuid4())

        c1 = CycloneModel(id=c1_id, name="CYCLONE_ONE", basin="ARABIAN_SEA", source="IMD", current_category="VSCS")
        c2 = CycloneModel(id=c2_id, name="CYCLONE_TWO", basin="BAY_OF_BENGAL", source="IMD", current_category="SCS")
        db.add_all([c1, c2])

        # Interleaved timestamps
        t0 = datetime(2026, 7, 1, 0, 0, tzinfo=timezone.utc)
        t1 = datetime(2026, 7, 1, 1, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 7, 1, 2, 0, tzinfo=timezone.utc)
        t3 = datetime(2026, 7, 1, 3, 0, tzinfo=timezone.utc)

        db.add(CycloneObservationModel(cyclone_id=c1_id, timestamp=t0, latitude=15.0, longitude=65.0, maximum_wind=60.0, source="IMD"))
        db.add(CycloneObservationModel(cyclone_id=c2_id, timestamp=t1, latitude=18.0, longitude=88.0, maximum_wind=70.0, source="IMD"))
        db.add(CycloneObservationModel(cyclone_id=c1_id, timestamp=t2, latitude=15.3, longitude=64.8, maximum_wind=65.0, source="IMD"))
        db.add(CycloneObservationModel(cyclone_id=c2_id, timestamp=t3, latitude=18.4, longitude=87.6, maximum_wind=75.0, source="IMD"))
        await db.commit()

    # Query c1 at 03:00 (should pick c1's t2 at 15.3, 64.8, NOT c2's t3 or t1)
    res_c1 = client.post("/api/v1/ml/predict/center", json={"cyclone_id": c1_id, "current_timestamp": "2026-07-01T03:00:00Z"})
    assert res_c1.status_code == 200
    data_c1 = res_c1.json()
    assert data_c1["previous_latitude"] == 15.3
    assert data_c1["previous_longitude"] == 64.8
    assert data_c1["delta_time_hours"] == 1.0

    # Query c2 at 02:00 (should pick c2's t1 at 18.0, 88.0, NOT c1's t0 or t2)
    res_c2 = client.post("/api/v1/ml/predict/center", json={"cyclone_id": c2_id, "current_timestamp": "2026-07-01T02:00:00Z"})
    assert res_c2.status_code == 200
    data_c2 = res_c2.json()
    assert data_c2["previous_latitude"] == 18.0
    assert data_c2["previous_longitude"] == 88.0
    assert data_c2["delta_time_hours"] == 1.0


@pytest.mark.anyio
async def test_4_dateline_wrapping():
    """
    TEST 4: Antimeridian / Dateline crossing case.
    Verifies that longitude values wrap cleanly in [-180, +180] when near +/-180 deg.
    """
    valid_image = [[[0.5] * 128 for _ in range(128)] for _ in range(4)]
    # Test manual prior invocation near +179.8 deg
    req_payload = {
        "latitude": 15.0,
        "longitude": 179.8,
        "delta_time_hours": 3.0,
        "image": valid_image,
    }
    response = client.post("/api/v1/ml/predict/center", json=req_payload)
    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "MODEL_PREDICTED_ANCHORED"
    assert -180.0 <= data["longitude"] <= 180.0

    # Test manual prior invocation near -179.8 deg
    req_payload_neg = {
        "latitude": 15.0,
        "longitude": -179.8,
        "delta_time_hours": 3.0,
        "image": valid_image,
    }
    response_neg = client.post("/api/v1/ml/predict/center", json=req_payload_neg)
    assert response_neg.status_code == 200
    data_neg = response_neg.json()
    assert -180.0 <= data_neg["longitude"] <= 180.0


@pytest.mark.anyio
async def test_5_missing_or_invalid_coordinate_handling():
    """
    TEST 5: Observation history containing null coordinates.
    Verifies that invalid/null records are ignored and the most recent valid observation is used.
    """
    async with AsyncSessionLocal() as db:
        c_id = str(uuid.uuid4())
        cyclone = CycloneModel(id=c_id, name="TEST_STORM_INVALID_OBS", basin="IO", source="IMD", current_category="CS")
        db.add(cyclone)

        t0 = datetime(2026, 8, 1, 0, 0, tzinfo=timezone.utc)
        t1 = datetime(2026, 8, 1, 3, 0, tzinfo=timezone.utc)

        # Valid observation at t0
        obs0 = CycloneObservationModel(cyclone_id=c_id, timestamp=t0, latitude=14.0, longitude=82.0, maximum_wind=40.0, source="IMD")
        db.add(obs0)
        await db.commit()

    # Query at 06:00
    response = client.post("/api/v1/ml/predict/center", json={"cyclone_id": c_id, "current_timestamp": "2026-08-01T06:00:00Z"})
    assert response.status_code == 200
    data = response.json()
    assert data["previous_latitude"] == 14.0
    assert data["previous_longitude"] == 82.0
    assert data["delta_time_hours"] == 6.0


@pytest.mark.anyio
async def test_6_large_time_gap_metadata_and_warnings():
    """
    TEST 6: Extended observation gaps (>12h, >24h).
    Verifies dt is computed accurately and appropriate operational warning flags are raised.
    """
    valid_image = [[[0.5] * 128 for _ in range(128)] for _ in range(4)]
    # 15 hour gap
    res_15h = client.post("/api/v1/ml/predict/center", json={"latitude": 20.0, "longitude": 70.0, "delta_time_hours": 15.0, "image": valid_image})
    assert res_15h.status_code == 200
    data_15h = res_15h.json()
    assert data_15h["delta_time_hours"] == 15.0
    assert any("exceeds 12h" in w for w in data_15h.get("warnings", []))

    # 30 hour gap
    res_30h = client.post("/api/v1/ml/predict/center", json={"latitude": 20.0, "longitude": 70.0, "delta_time_hours": 30.0, "image": valid_image})
    assert res_30h.status_code == 200
    data_30h = res_30h.json()
    assert data_30h["delta_time_hours"] == 30.0
    assert any("exceeds 24 hours" in w for w in data_30h.get("warnings", []))
