"""
SHAKTI AI — Real MOSDAC → Unified Orchestrator Integration Test Suite
======================================================================
Module: backend.tests.test_real_mosdac_orchestrator
Author: SHAKTI AI Core ML Engineering
Phase: 4.10B-2D

Validates end-to-end integration of Real MOSDAC INSAT-3DS HDF5 products
into the Unified Cyclone Intelligence Orchestration Pipeline:
1. Real HDF5 file exists and SHA256 is intact.
2. Unified forecast with satellite_source="REAL_MOSDAC_FILE" processes HDF5 correctly.
3. Database anchor is resolved and applied for geographic windowing.
4. Anchored center detector executes on real satellite tensor (1, 4, 128, 128).
5. Accurate, truthful multi-modal provenance returned.
6. PMW zero-fill status and warnings are propagated.
7. Intensity, RI, and Track models execute alongside real satellite center detection.
8. Fallback handling when anchor is missing.
9. Security / path traversal protection on custom file paths.
10. Checkpoint hash immutability verified throughout execution.
"""

import os
import uuid
import hashlib
import asyncio
from datetime import datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import AsyncSessionLocal, Base, engine
from app.models.cyclone import CycloneModel, CycloneObservationModel
from app.satellite.hdf5_parser import real_mosdac_parser

client = TestClient(app)

REAL_FILE_PATH = os.path.normpath(
    os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "data", "raw", "satellite samples", "3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5"
    )
)

EXPECTED_HDF5_SHA256 = "28870c244a987b4b98ab6affe10e5bdd34ad422471bd2c2aba8c1544954e4e08"

EXPECTED_CHECKPOINT_HASHES = {
    "anchored_best_candidate.pt": "19876f9f6a4c510fd0ba01bfc5265ad7f9bb02487a0eddcd99865d39565eabbd",
    "best_candidate.pt": "4498a7e76e05b2428bae717d0ef6349323d13183d03e54118c4d40e0c2f3da18",
    "center_best.pt": "56d075e2d255e0d08c53b241b2313bce99d29aa9f6b8c556b835eb3a646c9667",
}


@pytest.fixture(autouse=True, scope="module")
def init_db_module():
    async def _init():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    asyncio.run(_init())
    yield


def test_1_real_hdf5_file_integrity():
    """Test 1: Verify that the real MOSDAC HDF5 file exists and SHA256 is unchanged."""
    assert os.path.exists(REAL_FILE_PATH), f"Real file missing: {REAL_FILE_PATH}"
    actual_hash = real_mosdac_parser.calculate_file_sha256(REAL_FILE_PATH)
    assert actual_hash == EXPECTED_HDF5_SHA256, f"HDF5 SHA256 mismatch: {actual_hash}"


def test_2_unified_forecast_with_real_mosdac():
    """Test 2: Full unified forecast combining 8 DB observations + Real MOSDAC HDF5 product."""
    c_id = str(uuid.uuid4())
    base_time = datetime(2026, 9, 25, 0, 0, tzinfo=timezone.utc)
    target_time = datetime(2026, 9, 25, 23, 30, tzinfo=timezone.utc).isoformat()

    async def _setup():
        async with AsyncSessionLocal() as db:
            cyclone = CycloneModel(
                id=c_id,
                name="TEST_REAL_MOSDAC_STORM",
                basin="BAY_OF_BENGAL",
                source="IMD",
                current_category="VSCS",
                is_active=True
            )
            db.add(cyclone)

            # 8 sequential 3-hourly observations leading up to 2026-09-25 21:00 UTC
            for i in range(8):
                obs = CycloneObservationModel(
                    cyclone_id=c_id,
                    timestamp=base_time + timedelta(hours=i * 3),
                    latitude=13.0 + (i * 0.3),  # ends around 15.1°N
                    longitude=84.5 + (i * 0.25), # ends around 86.25°E (Bay of Bengal anchor)
                    maximum_wind=55.0 + (i * 5),
                    central_pressure=990.0 - (i * 2),
                    source="IMD"
                )
                db.add(obs)
            await db.commit()

    asyncio.run(_setup())

    # Call unified forecast with real satellite source
    response = client.post("/api/v1/ml/forecast", json={
        "cyclone_id": c_id,
        "current_timestamp": target_time,
        "satellite_source": "REAL_MOSDAC_FILE"
    })
    assert response.status_code == 200
    data = response.json()

    # 1. Structure & Cyclone ID
    assert data["cyclone_id"] == c_id

    # 2. Center Prediction from Real Satellite
    assert data["center"] is not None
    assert data["center"]["source"] == "MODEL_PREDICTED_ANCHORED"
    assert data["center"]["status"] == "PREDICTED"
    assert data["center"]["latitude"] is not None
    assert data["center"]["longitude"] is not None
    assert data["center"]["delta_latitude"] is not None
    assert data["center"]["delta_longitude"] is not None
    assert data["center"]["confidence"] is None
    assert data["center"]["confidence_status"] == "UNCALIBRATED"

    # 3. Satellite Observation Metadata & Contract
    sat_obs = data.get("satellite_observation")
    assert sat_obs is not None
    assert sat_obs["provenance"] == "REAL_MOSDAC_INSAT3DS"
    assert sat_obs["pmw_status"] == "ZERO_FILLED"
    assert sat_obs["channels"] == ["IR", "WV", "VIS", "PMW"]
    assert "INSAT-3DS" in sat_obs["source"]

    # 4. Other Model Predictions Co-exist
    assert data["intensity"] is not None
    assert data["intensity"]["maximum_sustained_wind_kmh"] > 0
    assert data["rapid_intensification"] is not None
    assert 0.0 <= data["rapid_intensification"]["risk_probability"] <= 1.0
    assert data["track_forecast"] is not None
    assert len(data["track_forecast"]["forecast"]) == 4
    assert [pt["lead_hours"] for pt in data["track_forecast"]["forecast"]] == [6, 12, 24, 48]

    # 5. Granular Multi-Modal Provenance
    prov = data["provenance"]
    assert prov["baseline_data"] == "DATABASE_OBSERVED"
    assert prov["satellite"] == "REAL_MOSDAC_INSAT3DS"
    assert prov["center"] == "MODEL_PREDICTED_ANCHORED"
    assert prov["intensity"] == "MODEL_PREDICTED"
    assert prov["rapid_intensification"] == "MODEL_PREDICTED"
    assert prov["track_forecast"] == "MODEL_PREDICTED"

    # 6. Warnings
    assert any("PMW channel unavailable" in w for w in data["warnings"])


def test_3_real_mosdac_fallback_without_anchor():
    """Test 3: Real MOSDAC requested for genesis storm with 0 prior observations triggers safe fallback."""
    c_id = str(uuid.uuid4())
    async def _setup():
        async with AsyncSessionLocal() as db:
            cyclone = CycloneModel(
                id=c_id,
                name="TEST_REAL_GENESIS_NO_ANCHOR",
                basin="BAY_OF_BENGAL",
                source="IMD",
                current_category="D",
                is_active=True
            )
            db.add(cyclone)
            # Only 1 observation at target time -> no PRIOR observation exists
            obs = CycloneObservationModel(
                cyclone_id=c_id,
                timestamp=datetime(2026, 9, 25, 23, 30, tzinfo=timezone.utc),
                latitude=15.0,
                longitude=86.0,
                maximum_wind=30.0,
                central_pressure=1004.0,
                source="IMD"
            )
            db.add(obs)
            await db.commit()

    asyncio.run(_setup())

    response = client.post("/api/v1/ml/forecast", json={
        "cyclone_id": c_id,
        "current_timestamp": "2026-09-25T23:30:00Z",
        "satellite_source": "REAL_MOSDAC_FILE"
    })
    assert response.status_code == 200
    data = response.json()

    assert data["center"]["source"] == "FALLBACK_NO_ANCHOR"
    assert data["center"]["status"] == "INITIAL_OBSERVATION_NO_ANCHOR"
    assert data["center"]["latitude"] is None
    assert data["provenance"]["satellite"] == "UNAVAILABLE_NO_ANCHOR"
    assert data["satellite_observation"] is None


def test_4_path_traversal_protection():
    """Test 4: Attempting to supply unauthorized paths outside data/raw triggers safe rejection."""
    c_id = str(uuid.uuid4())
    async def _setup():
        async with AsyncSessionLocal() as db:
            cyclone = CycloneModel(
                id=c_id,
                name="TEST_SECURITY_STORM",
                basin="BAY_OF_BENGAL",
                source="IMD",
                current_category="CS",
                is_active=True
            )
            db.add(cyclone)
            obs = CycloneObservationModel(
                cyclone_id=c_id,
                timestamp=datetime(2026, 9, 25, 12, 0, tzinfo=timezone.utc),
                latitude=14.0,
                longitude=85.0,
                maximum_wind=45.0,
                source="IMD"
            )
            db.add(obs)
            await db.commit()

    asyncio.run(_setup())

    # Path traversal attempt
    response = client.post("/api/v1/ml/forecast", json={
        "cyclone_id": c_id,
        "current_timestamp": "2026-09-25T18:00:00Z",
        "satellite_source": "REAL_MOSDAC_FILE",
        "satellite_file_path": "../../etc/passwd.h5"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["provenance"]["satellite"] == "ERROR_UNAVAILABLE"
    assert any("Access denied" in w or "failed" in w for w in data["warnings"])


def test_5_checkpoint_immutability_verified():
    """Test 5: Verify all ML model checkpoint weights remain unmodified."""
    base_models = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")
    for name, expected_hash in EXPECTED_CHECKPOINT_HASHES.items():
        if name == "center_best.pt":
            cp_path = os.path.join(base_models, "center_detector", "best.pt")
        else:
            cp_path = os.path.join(base_models, "center_detector", name)

        assert os.path.exists(cp_path)
        with open(cp_path, "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest()
        assert h == expected_hash, f"Checkpoint {name} hash mismatch!"
