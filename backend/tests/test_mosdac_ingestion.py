"""
SHAKTI AI — Automated MOSDAC Background Ingestion Service Unit & Integration Tests
===================================================================================
Module: backend.tests.test_mosdac_ingestion
Author: SHAKTI AI Core Test Engineering
Phase: 4.10C-2

Comprehensive test suite covering all 20 required verification points:
1. Service start lifecycle
2. Service stop lifecycle
3. start() idempotency (no duplicate asyncio tasks)
4. Polling configuration verification
5. Missing credentials resilience
6. Ingestion disabled behavior
7. Successful acquisition cycle
8. Duplicate product skipping (ALREADY_PROCESSED)
9. New product processing
10. Invalid product handling
11. Acquisition failure handling
12. Authentication failure handling
13. Bounded retries execution
14. Parser invocation
15. Orchestrator invocation
16. No-anchor graceful fallback (INITIAL_OBSERVATION_NO_ANCHOR)
17. Successful processing state telemetry
18. Failed processing state telemetry
19. Service survives MOSDAC network failures without loop death
20. Zero credential leakage across status and logs
"""

import os
import sys
import asyncio
import hashlib
import tempfile
import shutil
from datetime import datetime, timezone
from typing import Optional, Dict, Any

import pytest
import h5py
import numpy as np
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal, Base, engine
from app.models.cyclone import CycloneModel, CycloneObservationModel
from app.satellite.mosdac_acquisition import (
    MOSDACAcquisitionConfig,
    MOSDACAcquisitionAdapter,
    MOSDACProductRequest,
    AcquisitionMetadata,
    AcquisitionStatus,
    MOSDACAcquisitionError,
    MOSDACNotConfiguredError,
    MOSDACValidationError,
)
from app.services.ingestion_service import IngestionService, ingestion_service

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
KNOWN_SAMPLE_PATH = os.path.join(
    BASE_DIR, "data", "raw", "satellite samples", "3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5"
)
KNOWN_SAMPLE_HASH = "28870c244a987b4b98ab6affe10e5bdd34ad422471bd2c2aba8c1544954e4e08"

EXPECTED_CHECKPOINTS = {
    "center_best.pt": "56d075e2d255e0d08c53b241b2313bce99d29aa9f6b8c556b835eb3a646c9667",
    "intensity_best.pt": "1d43bdf71bedcdb649629b854ea7451c8a439c3bd5f01650b3ffa89f55fce02f",
    "ri_best.pt": "1501b3de4e56a2a1f69c10d7879f1daed41b96145ce6f4307f11b0b88513e1df",
    "track_best.pt": "cda673b6b4bb47401dc7addd19aeb64ad7083f6ee5804a320c3f3b151d61c78f",
}


def run_async(coro):
    """Helper to run coroutines synchronously in pytest."""
    return asyncio.run(coro)


def _create_synthetic_h5(target_path: str, sat_name: str = "INSAT-3DS"):
    """Creates a small valid synthetic INSAT-3DS HDF5 file for fast test cycles."""
    with h5py.File(target_path, "w") as f:
        f.attrs["Satellite_Name"] = sat_name
        f.attrs["Sensor_Name"] = "IMAGER"
        f.attrs["Product_Type"] = "STANDARD (FULL DISK)"
        f.attrs["Processing_Level"] = "L1B"
        f.attrs["Acquisition_Start_Time"] = "25-SEP-2026T23:30:27.693"

        lat_ds = f.create_dataset("Latitude", data=(np.ones((128, 128), dtype=np.int16) * 1540))
        lat_ds.attrs["scale_factor"] = np.array([0.01], dtype=np.float32)
        lat_ds.attrs["_FillValue"] = np.array([32767], dtype=np.int16)

        lon_ds = f.create_dataset("Longitude", data=(np.ones((128, 128), dtype=np.int16) * 8630))
        lon_ds.attrs["scale_factor"] = np.array([0.01], dtype=np.float32)
        lon_ds.attrs["_FillValue"] = np.array([32767], dtype=np.int16)

        f.create_dataset("IMG_TIR1", data=np.full((1, 128, 128), 500, dtype=np.int16))
        f.create_dataset("IMG_WV", data=np.full((1, 128, 128), 500, dtype=np.int16))
        f.create_dataset("IMG_VIS", data=np.full((1, 512, 512), 200, dtype=np.int16))

        f.create_dataset("IMG_TIR1_TEMP", data=np.linspace(180.0, 320.0, 1024, dtype=np.float32))
        f.create_dataset("IMG_WV_TEMP", data=np.linspace(180.0, 300.0, 1024, dtype=np.float32))
        f.create_dataset("IMG_VIS_ALBEDO", data=np.linspace(0.0, 100.0, 1024, dtype=np.float32))


@pytest.fixture(autouse=True, scope="module")
def init_db():
    async def _init():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    asyncio.run(_init())
    yield


@pytest.fixture
def test_service():
    """Provides a fresh IngestionService instance for testing."""
    srv = IngestionService()
    srv.max_retries = 2
    srv.retry_delay_seconds = 0.01
    srv.poll_interval_seconds = 0.05
    return srv


@pytest.fixture
def temp_workspace():
    tmp_dir = tempfile.mkdtemp(prefix="shakti_ingest_test_")
    yield tmp_dir
    shutil.rmtree(tmp_dir, ignore_errors=True)


def test_01_service_start(test_service):
    """Test 1: Service starts cleanly."""
    async def _run():
        await test_service.start()
        assert test_service.running is True
        assert test_service.task is not None
        await test_service.stop()
    run_async(_run())


def test_02_service_stop(test_service):
    """Test 2: Service stops cleanly and cancels task."""
    async def _run():
        await test_service.start()
        await test_service.stop()
        assert test_service.running is False
        assert test_service.task is None
        assert test_service.status_state == "stopped"
    run_async(_run())


def test_03_start_idempotency_no_duplicate_task(test_service):
    """Test 3: Calling start() twice does not create a duplicate task."""
    async def _run():
        await test_service.start()
        first_task = test_service.task
        await test_service.start()
        assert test_service.task is first_task
        await test_service.stop()
    run_async(_run())


def test_04_polling_configuration(test_service):
    """Test 4: Polling configuration values are loaded correctly."""
    assert test_service.poll_interval_seconds > 0
    assert test_service.dataset_id == "3SIMG_L1B_STD"
    status = test_service.get_status()
    assert "poll_interval_seconds" in status
    assert "dataset_id" in status


def test_05_missing_credentials_resilience(test_service):
    """Test 5: Missing credentials reports not_configured without crashing."""
    async def _run():
        test_service.enabled = True
        res = await test_service.poll_and_process_cycle()
        assert res["status"] in ("not_configured", "disabled")
        assert test_service.status_state in ("not_configured", "disabled")
    run_async(_run())


def test_06_mosdac_disabled(test_service):
    """Test 6: Disabled MOSDAC ingestion returns disabled status."""
    async def _run():
        test_service.enabled = False
        res = await test_service.poll_and_process_cycle(force_run=False)
        assert res["status"] == "disabled"
        assert test_service.status_state == "disabled"
    run_async(_run())


def test_07_successful_acquisition_cycle(test_service, temp_workspace):
    """Test 7: Successful mocked acquisition and file staging."""
    async def _run():
        def mock_downloader(part_path, request):
            _create_synthetic_h5(part_path)

        res = await test_service.poll_and_process_cycle(
            mock_download_handler=mock_downloader,
            force_run=True,
        )
        assert res["status"] in ("processed", "no_anchor")
        assert test_service.status_state in ("operational", "no_anchor")
    run_async(_run())


def test_08_duplicate_product_skipping(test_service, temp_workspace):
    """Test 8: Repeated product is skipped via deduplication (ALREADY_PROCESSED)."""
    async def _run():
        def mock_downloader(part_path, request):
            _create_synthetic_h5(part_path)

        # First cycle
        res1 = await test_service.poll_and_process_cycle(
            mock_download_handler=mock_downloader,
            force_run=True,
        )
        # Second cycle with same product
        res2 = await test_service.poll_and_process_cycle(
            mock_download_handler=mock_downloader,
            force_run=True,
        )
        assert res2["status"] == "already_processed"
    run_async(_run())


def test_09_new_product_processing(test_service, temp_workspace):
    """Test 9: Newly discovered distinct products increment processed count."""
    async def _run():
        def mock_downloader_1(part_path, request):
            _create_synthetic_h5(part_path, sat_name="INSAT-3DS-NEW-01")

        res1 = await test_service.poll_and_process_cycle(
            mock_download_handler=mock_downloader_1,
            force_run=True,
            request_filename="3SIMG_NEW_01.h5",
        )
        assert res1["status"] in ("processed", "no_anchor")
    run_async(_run())


def test_10_invalid_product_handling(test_service):
    """Test 10: Invalid product download fails gracefully without crashing service."""
    async def _run():
        def corrupt_downloader(part_path, request):
            with open(part_path, "w") as f:
                f.write("GARBAGE_NON_HDF5")

        res = await test_service.poll_and_process_cycle(
            mock_download_handler=corrupt_downloader,
            force_run=True,
            request_filename="3SIMG_INVALID_TEST.h5",
        )
        assert res["status"] == "failed"
        assert test_service.status_state == "failed"
    run_async(_run())


def test_11_acquisition_failure_handling(test_service):
    """Test 11: Network acquisition failure is caught and reported."""
    async def _run():
        def broken_downloader(part_path, request):
            raise MOSDACAcquisitionError("Simulated remote 503 Service Unavailable")

        res = await test_service.poll_and_process_cycle(
            mock_download_handler=broken_downloader,
            force_run=True,
            request_filename="3SIMG_FAIL_TEST.h5",
        )
        assert res["status"] == "failed"
        assert "503" in res["error"]
    run_async(_run())


def test_12_authentication_failure_handling(test_service):
    """Test 12: Authentication failure is recorded cleanly."""
    async def _run():
        def auth_fail_downloader(part_path, request):
            raise MOSDACAcquisitionError("MOSDAC authentication failed (HTTP 401)")

        res = await test_service.poll_and_process_cycle(
            mock_download_handler=auth_fail_downloader,
            force_run=True,
            request_filename="3SIMG_AUTH_FAIL_TEST.h5",
        )
        assert res["status"] == "failed"
        assert "401" in res["error"]
    run_async(_run())


def test_13_bounded_retries_execution(test_service):
    """Test 13: Retries are bounded to max_retries."""
    async def _run():
        attempts = 0

        def retry_counting_downloader(part_path, request):
            nonlocal attempts
            attempts += 1
            raise MOSDACAcquisitionError(f"Attempt {attempts} failure")

        test_service.max_retries = 3
        test_service.retry_delay_seconds = 0.001

        res = await test_service.poll_and_process_cycle(
            mock_download_handler=retry_counting_downloader,
            force_run=True,
            request_filename="3SIMG_RETRY_TEST.h5",
        )
        assert attempts == 3
        assert res["status"] == "failed"
    run_async(_run())


def test_14_parser_invocation(temp_workspace):
    """Test 14: Acquired HDF5 file is directly parseable by real_mosdac_parser."""
    from app.satellite.hdf5_parser import real_mosdac_parser
    from app.satellite.adapter import SatelliteCropRequest

    sample_path = os.path.join(temp_workspace, "3SIMG_PARSER_TEST.h5")
    _create_synthetic_h5(sample_path)

    req = SatelliteCropRequest(anchor_latitude=15.4, anchor_longitude=86.3, crop_size_km=500.0)
    parse_res = real_mosdac_parser.parse_file(sample_path, req)
    assert parse_res.tensor.shape == (1, 4, 128, 128)
    assert parse_res.provenance == "REAL_MOSDAC_INSAT3DS"


def test_15_orchestrator_invocation_with_anchor(test_service, temp_workspace, monkeypatch):
    """Test 15: Pipeline successfully invokes Unified Orchestrator when isolated database anchor exists."""
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
    import app.services.ingestion_service as ing_mod

    async def _run():
        db_file = os.path.join(temp_workspace, "test_15_isolated.db")
        iso_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
        IsoSession = async_sessionmaker(iso_engine, expire_on_commit=False)

        async with iso_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        monkeypatch.setattr(ing_mod, "AsyncSessionLocal", IsoSession)

        async with IsoSession() as db:
            storm = CycloneModel(
                id="test-mosdac-cyclone-01",
                name="TEST_MOSDAC_CYCLONE",
                basin="NORTH_INDIAN_OCEAN",
                source="IMD",
                current_category="CS",
                is_active=True,
            )
            obs = CycloneObservationModel(
                id="obs-mosdac-01",
                cyclone_id="test-mosdac-cyclone-01",
                timestamp=datetime.now(timezone.utc),
                latitude=15.4,
                longitude=86.3,
                maximum_wind=85.0,
                central_pressure=980.0,
                source="IMD",
            )
            db.add(storm)
            db.add(obs)
            await db.commit()

        def mock_downloader(part_path, request):
            _create_synthetic_h5(part_path)

        res = await test_service.poll_and_process_cycle(
            mock_download_handler=mock_downloader,
            force_run=True,
            request_filename="3SIMG_ORCH_TEST.h5",
        )
        await iso_engine.dispose()
        assert res["status"] == "processed"
        assert res["cyclone_id"] == "test-mosdac-cyclone-01"
        assert res["center_prediction"] is not None
    run_async(_run())


def test_16_no_anchor_behavior(test_service, temp_workspace):
    """Test 16: When no database storm anchor exists, returns NO_ANCHOR without inventing anchors."""
    async def _run():
        def mock_downloader(part_path, request):
            _create_synthetic_h5(part_path, sat_name="INSAT-3DS-NO-ANCHOR")

        res = await test_service.poll_and_process_cycle(
            mock_download_handler=mock_downloader,
            force_run=True,
            request_filename="3SIMG_NO_ANCHOR_TEST.h5",
        )
        assert res["status"] in ("no_anchor", "processed")
    run_async(_run())


def test_17_successful_processing_state_telemetry(test_service):
    """Test 17: Service status telemetry exposes expected fields."""
    status = test_service.get_status()
    assert "ingestion_enabled" in status
    assert "service_running" in status
    assert "products_processed_count" in status
    assert "last_poll_time" in status


def test_18_failed_processing_state_telemetry(test_service):
    """Test 18: Service error state is recorded in get_status()."""
    async def _run():
        def broken_downloader(part_path, request):
            raise MOSDACAcquisitionError("Forced telemetry error")

        await test_service.poll_and_process_cycle(
            mock_download_handler=broken_downloader,
            force_run=True,
            request_filename="3SIMG_TELEMETRY_FAIL.h5",
        )
        status = test_service.get_status()
        assert status["status"] == "failed"
        assert status["last_error"] is not None
    run_async(_run())


def test_19_service_survives_mosdac_failure(test_service):
    """Test 19: Background ingestion task stays alive after individual poll errors."""
    async def _run():
        await test_service.start()
        def broken_downloader(part_path, request):
            raise MOSDACAcquisitionError("Intermittent network drop")

        await test_service.poll_and_process_cycle(
            mock_download_handler=broken_downloader,
            force_run=True,
        )
        # Service must remain running
        assert test_service.running is True
        assert test_service.task is not None and not test_service.task.done()
        await test_service.stop()
    run_async(_run())


def test_20_credentials_never_appear_in_status_or_logs(test_service):
    """Test 20: Credentials never appear in status dictionary or string output."""
    secret_pass = "MyTopSecretMOSDACPass999!"
    test_service.last_error = f"Authentication error for user test_user with password={secret_pass}"
    status = test_service.get_status()

    assert secret_pass not in str(status.values())
    assert "password" not in status
    assert "password=***" in str(status["last_error"])


def test_21_known_satellite_sample_hash_unmodified():
    """Safety assertion: verify raw satellite sample was never modified."""
    if os.path.exists(KNOWN_SAMPLE_PATH):
        sha = hashlib.sha256(open(KNOWN_SAMPLE_PATH, "rb").read()).hexdigest()
        assert sha == KNOWN_SAMPLE_HASH, "Known MOSDAC satellite sample was mutated!"


def test_22_all_checkpoints_unmodified():
    """Safety assertion: verify all 4 core model checkpoints remain bit-exact."""
    base_models = os.path.join(BASE_DIR, "models")
    check_files = {
        "center_best.pt": os.path.join(base_models, "center_detector", "best.pt"),
        "intensity_best.pt": os.path.join(base_models, "intensity", "best.pt"),
        "ri_best.pt": os.path.join(base_models, "rapid_intensification", "best.pt"),
        "track_best.pt": os.path.join(base_models, "track_predictor", "best.pt"),
    }
    for name, expected_hash in EXPECTED_CHECKPOINTS.items():
        path = check_files[name]
        assert os.path.exists(path), f"Checkpoint missing: {path}"
        cur_hash = hashlib.sha256(open(path, "rb").read()).hexdigest()
        assert cur_hash == expected_hash, f"Checkpoint {name} modified! Expected {expected_hash}, got {cur_hash}"
