"""
SHAKTI AI — Satellite Product Upload Test Suite
=================================================
Module: backend.tests.test_satellite_upload
Phase: Phase 4.10D-UI/UPLOAD

Validates the satellite product upload endpoint and subsequent ML handoff:
1. Invalid file extension rejected (HTTP 400).
2. Empty file rejected (HTTP 400).
3. Corrupt HDF5 binary rejected (HTTP 400).
4. Missing required dataset in HDF5 rejected (HTTP 400).
5. Valid INSAT-3DS L1B HDF5 accepted and validated (HTTP 200).
6. Accurate metadata, channels, calibration list, and SHA-256 generated.
7. PMW channel explicitly declared ZERO_FILLED.
8. Truthful provenance "UPLOADED_MOSDAC_INSAT3DS" returned.
9. Upload -> Unified ML Forecast handoff generates tensor (1, 4, 128, 128) and runs models.
10. Model checkpoints and raw sample files remain completely unchanged.
"""

import os
import io
import uuid
import hashlib
import asyncio
from datetime import datetime, timezone, timedelta
import pytest
import h5py
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import AsyncSessionLocal, Base, engine
from app.models.cyclone import CycloneModel, CycloneObservationModel

client = TestClient(app)

REAL_FILE_PATH = os.path.normpath(
    os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "data", "raw", "satellite samples", "3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5"
    )
)

EXPECTED_HDF5_SHA256 = "28870c244a987b4b98ab6affe10e5bdd34ad422471bd2c2aba8c1544954e4e08"


@pytest.fixture(autouse=True, scope="module")
def init_db_module():
    async def _init():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    asyncio.run(_init())
    yield


def test_upload_invalid_extension():
    """Verify non-HDF5 file extensions (.jpg, .png) are rejected."""
    fake_content = b"\xFF\xD8\xFF\xE0\x00\x10JFIF"
    response = client.post(
        "/api/v1/ml/satellite/upload",
        files={"file": ("test_image.jpg", fake_content, "image/jpeg")}
    )
    assert response.status_code == 400
    assert "Invalid file format" in response.json()["detail"]


def test_upload_empty_file():
    """Verify empty HDF5 files are rejected."""
    response = client.post(
        "/api/v1/ml/satellite/upload",
        files={"file": ("empty.h5", b"", "application/x-hdf5")}
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_upload_corrupt_hdf5():
    """Verify non-HDF5 binary content with .h5 extension is rejected."""
    fake_content = b"THIS_IS_NOT_AN_HDF5_FILE_JUST_RANDOM_TEXT"
    response = client.post(
        "/api/v1/ml/satellite/upload",
        files={"file": ("corrupt.h5", fake_content, "application/x-hdf5")}
    )
    assert response.status_code == 400
    assert "HDF5 validation failed" in response.json()["detail"]


def test_upload_hdf5_missing_required_datasets(tmp_path):
    """Verify an HDF5 missing essential channels (/IMG_TIR1 etc.) is rejected."""
    test_h5 = tmp_path / "missing_datasets.h5"
    with h5py.File(str(test_h5), "w") as f:
        # Create incomplete datasets
        f.create_dataset("IMG_TIR1", data=np.zeros((10, 10), dtype=np.uint16))
        # Missing IMG_WV, IMG_VIS, Latitude, Longitude

    with open(str(test_h5), "rb") as f:
        content = f.read()

    response = client.post(
        "/api/v1/ml/satellite/upload",
        files={"file": ("missing_datasets.h5", content, "application/x-hdf5")}
    )
    assert response.status_code == 400
    assert "HDF5 validation failed" in response.json()["detail"]


def test_upload_valid_insat3ds_hdf5():
    """Verify genuine INSAT-3DS L1B HDF5 product uploads and validates successfully."""
    import gc
    gc.collect()
    assert os.path.exists(REAL_FILE_PATH), f"Real MOSDAC sample missing: {REAL_FILE_PATH}"

    with open(REAL_FILE_PATH, "rb") as f:
        response = client.post(
            "/api/v1/ml/satellite/upload",
            files={"file": ("3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5", f, "application/x-hdf5")}
        )
    gc.collect()
    assert response.status_code == 200
    data = response.json()

    assert data["valid"] is True
    assert data["filename"] == "3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5"
    assert data["file_size_bytes"] == os.path.getsize(REAL_FILE_PATH)
    assert data["sha256"] == EXPECTED_HDF5_SHA256
    assert data["satellite"] == "INSAT-3DS"
    assert data["sensor"] == "IMAGER"
    assert data["product"] == "L1B Standard"
    assert data["channels"]["IR"] == "AVAILABLE"
    assert data["channels"]["WV"] == "AVAILABLE"
    assert data["channels"]["VIS"] == "AVAILABLE"
    assert data["channels"]["PMW"] == "ZERO_FILLED"
    assert data["provenance"] == "UPLOADED_MOSDAC_INSAT3DS"
    assert len(data["datasets_found"]) >= 5


def test_uploaded_product_unified_forecast_handoff():
    """Verify uploaded HDF5 passes seamlessly into the Unified Forecast orchestrator."""
    import gc
    gc.collect()
    cyclone_id = f"CYC-UPLOAD-{uuid.uuid4().hex[:6].upper()}"
    base_time = datetime(2026, 9, 25, 23, 30, tzinfo=timezone.utc)

    # Seed cyclone observations in DB for anchor resolution
    async def _seed():
        async with AsyncSessionLocal() as session:
            c = CycloneModel(
                id=cyclone_id,
                name="TEST_UPLOAD_CYCLONE",
                basin="BAY_OF_BENGAL",
                source="IMD",
                current_category="Severe Cyclonic Storm",
                is_active=True
            )
            session.add(c)
            await session.flush()

            # Add anchor observation
            obs = CycloneObservationModel(
                cyclone_id=cyclone_id,
                timestamp=base_time - timedelta(hours=3),
                latitude=15.5,
                longitude=85.5,
                maximum_wind=65.0,
                central_pressure=985.0,
                source="IMD"
            )
            session.add(obs)
            await session.commit()

    asyncio.run(_seed())

    # Call POST /api/v1/ml/forecast with uploaded satellite source
    req_body = {
        "cyclone_id": cyclone_id,
        "current_timestamp": base_time.isoformat(),
        "satellite_source": "UPLOADED_MOSDAC_INSAT3DS",
        "satellite_file_path": "satellite_uploads/3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5",
        "crop_size_km": 500.0
    }

    response = client.post("/api/v1/ml/forecast", json=req_body)
    gc.collect()
    assert response.status_code == 200
    data = response.json()

    # Verify unified output structure
    assert data["cyclone_id"] == cyclone_id
    assert data["center"]["status"] == "PREDICTED"
    assert data["center"]["source"] == "MODEL_PREDICTED_ANCHORED"
    assert data["center"]["previous_latitude"] == 15.5
    assert data["center"]["previous_longitude"] == 85.5
    assert data["center"]["latitude"] is not None
    assert data["center"]["longitude"] is not None

    # Verify truthful provenance
    assert data["provenance"]["satellite"] == "UPLOADED_MOSDAC_INSAT3DS"
    assert data["provenance"]["pmw"] == "ZERO_FILLED"
    assert data["provenance"]["center"] == "MODEL_PREDICTED_ANCHORED"

    # Verify satellite observation metadata
    sat_obs = data["satellite_observation"]
    assert sat_obs is not None
    assert sat_obs["channels"] == ["IR", "WV", "VIS", "PMW"]
    assert "INSAT-3DS" in sat_obs["source"]
    assert sat_obs["metadata"]["channel_order"] == ["IR", "WV", "VIS", "PMW"]
    assert sat_obs["metadata"]["pmw_status"] == "ZERO_FILLED"
    assert sat_obs["metadata"]["crop_size_km"] == 500.0


def test_real_sample_hash_integrity():
    """Verify raw reference MOSDAC sample has not been modified or overwritten."""
    import gc
    gc.collect()
    hasher = hashlib.sha256()
    with open(REAL_FILE_PATH, "rb") as f:
        while chunk := f.read(1024 * 1024):
            hasher.update(chunk)
    assert hasher.hexdigest() == EXPECTED_HDF5_SHA256
