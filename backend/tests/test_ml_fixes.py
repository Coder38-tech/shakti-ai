"""
Comprehensive verification tests for Phases 1-7 ML, Orchestrator, Ingestion, and AI Node fixes.
"""

import os
import math
import uuid
import tempfile
import shutil
from datetime import datetime, timezone, timedelta

import h5py
import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.main import app
from app.core.database import Base
from app.models.cyclone import CycloneModel, CycloneObservationModel
from app.models.registry import ModelRegistryModel
from app.ml.service import ml_service
from app.ml.intensity import IntensityEstimator
from app.ml.center_detection import AnchoredCenterDetector
from app.ml.track import TrackPredictor
from app.ml.rapid_intensification import (
    RIPredictor,
    PLATT_COEF,
    PLATT_INTERCEPT,
    CALIBRATED_DECISION_THRESHOLD,
)
from app.satellite.adapter import SatelliteCropRequest
from app.satellite.hdf5_parser import real_mosdac_parser
from app.services.orchestrator_service import orchestrator_service, _wind_to_knots
from app.schemas.orchestrator import UnifiedForecastRequest
from app.api.routes.ml import _persist_prediction_record
from app.ai import nodes as ai_nodes

client = TestClient(app)


def _create_synthetic_mosdac_h5(path: str, center_lat: float = 15.0, center_lon: float = 85.0) -> None:
    """Create a synthetic INSAT-3DS L1B HDF5 file matching real 3D dataset shapes (1, H, W) and LUT DNs."""
    nrows, ncols = 160, 160
    lat_1d = np.linspace(center_lat + 3.2, center_lat - 3.2, nrows, dtype=np.float32)
    lon_1d = np.linspace(center_lon - 3.2, center_lon + 3.2, ncols, dtype=np.float32)
    lon_grid, lat_grid = np.meshgrid(lon_1d, lat_1d)

    ir = np.full((1, nrows, ncols), 800, dtype=np.uint16)
    wv = np.full((1, nrows, ncols), 650, dtype=np.uint16)
    vis = np.full((1, nrows * 4, ncols * 4), 250, dtype=np.uint16)
    # Place a spatially distinct convective core near center so 250km vs 500km crops differ
    ir[0, 65:95, 65:95] = 200
    wv[0, 65:95, 65:95] = 220
    vis[0, 260:380, 260:380] = 900

    with h5py.File(path, "w") as hf:
        hf.attrs["Satellite_Name"] = "INSAT-3DS"
        lat_ds = hf.create_dataset("Latitude", data=(lat_grid * 100.0).astype(np.int16))
        lat_ds.attrs["scale_factor"] = np.array([0.01], dtype=np.float32)
        lat_ds.attrs["_FillValue"] = np.array([32767], dtype=np.int16)
        lon_ds = hf.create_dataset("Longitude", data=(lon_grid * 100.0).astype(np.int16))
        lon_ds.attrs["scale_factor"] = np.array([0.01], dtype=np.float32)
        lon_ds.attrs["_FillValue"] = np.array([32767], dtype=np.int16)
        hf.create_dataset("IMG_TIR1", data=ir)
        hf.create_dataset("IMG_WV", data=wv)
        hf.create_dataset("IMG_VIS", data=vis)


# ==============================================================================
# PHASE 1: INTENSITY ESTIMATION TESTS
# ==============================================================================


def test_phase1_intensity_validation_and_negative_clamping(monkeypatch):
    """IntensityEstimator must reject NaN/Inf/bad shape and clamp negative output to >= 0 knots."""
    est = IntensityEstimator()
    est.load()
    assert est.is_loaded is True

    # Invalid shape / NaN / Inf
    with pytest.raises(ValueError):
        est.predict(torch.tensor([[0.5, 0.5, 0.5]], dtype=torch.float32))
    with pytest.raises(ValueError):
        est.predict(torch.tensor([[0.5, float("nan"), 0.5, 0.5]], dtype=torch.float32))
    with pytest.raises(ValueError):
        est.predict(torch.tensor([[0.5, float("inf"), 0.5, 0.5]], dtype=torch.float32))

    # Negative output clamped cleanly to 0 knots / 0 km/h
    monkeypatch.setattr(est, "model", lambda x: torch.tensor([[-18.75]], dtype=torch.float32))
    res = est.predict(torch.tensor([[0.5, 0.5, 0.9, 0.5]], dtype=torch.float32))
    assert res["maximum_wind_knots"] == 0.0
    assert res["maximum_wind_kmh"] == 0.0
    assert res["category"] == "Low Pressure Area"
    assert res["wind_unit"] == "km/h"
    assert res["model_output_unit"] == "knots"


def test_phase1_intensity_knots_to_kmh_and_imd_boundaries(monkeypatch):
    """Predicted knots must be multiplied by 1.852 before applying official IMD km/h category thresholds."""
    est = IntensityEstimator()
    est.is_loaded = True
    est.device = torch.device("cpu")

    # Test pairs of (knots, expected_category) across all 8 IMD categories
    # Example: 40 kt * 1.852 = 74.08 km/h -> Cyclonic Storm (62-88 km/h), NOT Depression!
    boundary_cases = [
        (16.0, "Low Pressure Area"),           # 29.63 km/h (< 31)
        (17.0, "Depression"),                  # 31.48 km/h (31..49.9)
        (27.0, "Deep Depression"),             # 50.00 km/h (50..61.9)
        (40.0, "Cyclonic Storm"),              # 74.08 km/h (62..88.9)
        (55.0, "Severe Cyclonic Storm"),       # 101.86 km/h (89..117.9)
        (75.0, "Very Severe Cyclonic Storm"),  # 138.90 km/h (118..165.9)
        (95.0, "Extremely Severe Cyclonic Storm"),  # 175.94 km/h (166..221.9)
        (125.0, "Super Cyclonic Storm"),       # 231.50 km/h (>= 222)
    ]
    for knots, expected_cat in boundary_cases:
        monkeypatch.setattr(est, "model", lambda x, k=knots: torch.tensor([[k]], dtype=torch.float32))
        res = est.predict(torch.tensor([[0.5, 0.5, 0.8, 0.5]], dtype=torch.float32))
        assert res["maximum_wind_knots"] == pytest.approx(knots, abs=0.01)
        assert res["maximum_wind_kmh"] == pytest.approx(round(knots * 1.852, 2), abs=0.01)
        assert res["category"] == expected_cat


# ==============================================================================
# PHASE 2: CNN CENTER DETECTION & MOSDAC PARSER TESTS
# ==============================================================================


def test_phase2_cnn_image_validation_and_inference():
    """AnchoredCenterDetector must reject bad shapes/NaNs/out-of-bounds and succeed on valid (1,4,128,128)."""
    det = AnchoredCenterDetector()
    det.load()
    assert det.is_loaded is True

    valid_img = torch.full((1, 4, 128, 128), 0.5, dtype=torch.float32)
    out = det.predict_displacement(valid_img, prev_lat=15.0, prev_lon=85.0, delta_time_hours=3.0)
    assert math.isfinite(out["predicted_latitude"])
    assert math.isfinite(out["predicted_longitude"])
    assert -90.0 <= out["predicted_latitude"] <= 90.0
    assert -180.0 <= out["predicted_longitude"] <= 180.0

    # Invalid shape, NaN, out-of-[0, 1], integer dtype
    with pytest.raises(ValueError):
        det.predict_displacement(torch.full((1, 3, 128, 128), 0.5), 15.0, 85.0, 3.0)
    bad_nan = valid_img.clone()
    bad_nan[0, 0, 0, 0] = float("nan")
    with pytest.raises(ValueError):
        det.predict_displacement(bad_nan, 15.0, 85.0, 3.0)
    bad_range = valid_img.clone()
    bad_range[0, 0, 0, 0] = 1.5
    with pytest.raises(ValueError):
        det.predict_displacement(bad_range, 15.0, 85.0, 3.0)
    with pytest.raises(ValueError):
        det.predict_displacement(torch.zeros((1, 4, 128, 128), dtype=torch.int32), 15.0, 85.0, 3.0)


def test_phase2_center_endpoint_rejects_invalid_image_and_skips_missing():
    """POST /predict/center returns 422 on invalid tensor and SATELLITE_UNAVAILABLE when image omitted."""
    no_img = client.post(
        "/api/v1/ml/predict/center",
        json={"latitude": 15.0, "longitude": 85.0, "delta_time_hours": 3.0},
    )
    assert no_img.status_code == 200
    body = no_img.json()
    assert body["status"] == "SATELLITE_UNAVAILABLE"
    assert body["source"] == "IMAGE_NOT_PROVIDED"
    assert body["data_available"] is False

    bad_shape = client.post(
        "/api/v1/ml/predict/center",
        json={"latitude": 15.0, "longitude": 85.0, "delta_time_hours": 3.0, "image": [[[0.5] * 16] * 16] * 4},
    )
    assert bad_shape.status_code == 422


def test_phase2_mosdac_parser_honors_crop_size_km():
    """RealMOSDACParser must resample dynamically when crop_size_km differs from 500km native window."""
    tmpdir = tempfile.mkdtemp(prefix="shakti_crop_test_")
    try:
        h5_path = os.path.join(tmpdir, "sample.h5")
        _create_synthetic_mosdac_h5(h5_path, center_lat=15.0, center_lon=85.0)

        res_500 = real_mosdac_parser.parse_file(
            h5_path,
            SatelliteCropRequest(anchor_latitude=15.0, anchor_longitude=85.0, crop_size_km=500.0),
        )
        res_250 = real_mosdac_parser.parse_file(
            h5_path,
            SatelliteCropRequest(anchor_latitude=15.0, anchor_longitude=85.0, crop_size_km=250.0),
        )
        assert res_500.tensor.shape == (1, 4, 128, 128)
        assert res_250.tensor.shape == (1, 4, 128, 128)
        assert res_500.stats["PMW"]["status"] == "ZERO_FILLED"
        assert res_500.output_contract.metadata.pmw_status == "ZERO_FILLED"
        # Channel 3 (PMW) is zero-filled; IR channel should differ under 250km zoom vs 500km crop
        assert not torch.allclose(res_500.tensor[:, :3], res_250.tensor[:, :3])
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def test_phase2_orchestrator_satellite_parse_error_no_zero_tensor_cnn():
    """When REAL_MOSDAC_INSAT3DS fails to parse with a valid prior anchor, CNN must NOT run on an all-zero tensor."""
    import asyncio

    async def _run():
        tmpdir = tempfile.mkdtemp(prefix="shakti_parse_err_")
        try:
            db_file = os.path.join(tmpdir, "parse_err.db")
            iso_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
            IsoSession = async_sessionmaker(iso_engine, expire_on_commit=False)
            async with iso_engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            c_id = f"PARSEERR-{uuid.uuid4().hex[:8]}"
            t0 = datetime(2026, 9, 10, 0, 0, tzinfo=timezone.utc)
            async with IsoSession() as db:
                db.add(CycloneModel(id=c_id, name="PARSE_ERR", basin="IO", source="IMD", current_category="CS"))
                db.add(CycloneObservationModel(
                    cyclone_id=c_id,
                    timestamp=t0,
                    latitude=14.5,
                    longitude=84.5,
                    maximum_wind=60.0,
                    central_pressure=996.0,
                    source="IMD",
                ))
                await db.commit()

                res = await orchestrator_service.generate_unified_forecast(
                    db=db,
                    req=UnifiedForecastRequest(
                        cyclone_id=c_id,
                        current_timestamp=t0 + timedelta(hours=3),
                        satellite_source="REAL_MOSDAC_INSAT3DS",
                        satellite_file_path="definitely_missing_file.h5",
                    ),
                )
            await iso_engine.dispose()
            assert res.center.status == "SATELLITE_UNAVAILABLE"
            assert res.center.source == "SATELLITE_PARSE_ERROR"
            assert res.center.provenance == "SATELLITE_PARSE_ERROR"
            assert res.center.data_available is False
            assert res.center.latitude is None
            assert res.provenance["center"] == "SATELLITE_UNAVAILABLE"
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    asyncio.run(_run())


# ==============================================================================
# PHASE 3: LSTM TRACK PREDICTION & UNIT / CADENCE TESTS
# ==============================================================================


def test_phase3_track_horizons_timestamps_wrapping_and_clamping():
    """/predict/track returns exact [+6,+12,+24,+48]h points, ISO timestamps, wrapped lon, clamped lat."""
    pred = TrackPredictor()
    pred.load()
    assert pred.is_loaded is True
    assert pred.validate_input(torch.zeros((1, 8, 4), dtype=torch.float32)) is True
    assert pred.validate_input(torch.zeros((1, 5, 4), dtype=torch.float32)) is False
    nan_t = torch.zeros((1, 8, 4), dtype=torch.float32)
    nan_t[0, 0, 0] = float("nan")
    assert pred.validate_input(nan_t) is False

    base_ts = datetime(2026, 10, 1, 0, 0, tzinfo=timezone.utc)
    obs = [
        {
            "latitude": 14.0 + i * 0.2,
            "longitude": 179.5 if i >= 4 else 179.0,
            "wind_knots": 45.0 + i * 2.0,
            "pressure_hpa": 995.0 - i * 1.5,
            "timestamp": (base_ts + timedelta(hours=3 * i)).isoformat(),
        }
        for i in range(8)
    ]
    res = client.post("/api/v1/ml/predict/track", json={"cyclone_id": "PHASE3-TEST", "observations": obs})
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "PREDICTED"
    assert data["horizons_hours"] == [6, 12, 24, 48]
    pts = data["forecast"]
    assert len(pts) == 4
    expected_hours = [6, 12, 24, 48]
    last_ts = base_ts + timedelta(hours=21)
    for pt, h in zip(pts, expected_hours):
        assert pt["lead_hours"] == h
        assert pt["forecast_timestamp"] == (last_ts + timedelta(hours=h)).isoformat()
        assert -90.0 <= pt["latitude"] <= 90.0
        assert -180.0 <= pt["longitude"] <= 180.0


def test_phase3_wind_source_metadata_and_irregular_cadence():
    """Verify wind conversion uses source metadata (never >100 heuristic) and rejects irregular cadences."""
    # Source-driven conversion without magnitude heuristic
    assert _wind_to_knots(55.0, "IBTRACS") == pytest.approx(55.0)
    assert _wind_to_knots(120.0, "IMD") == pytest.approx(120.0 / 1.852)
    assert _wind_to_knots(55.0, "IMD") == pytest.approx(55.0 / 1.852)
    assert _wind_to_knots(None, "IMD") is None
    assert _wind_to_knots(-5.0, "IMD") is None

    # Irregular cadence (e.g. 12h gap instead of 3h) must not run LSTM track inference
    async def _run():
        tmpdir = tempfile.mkdtemp(prefix="shakti_cadence_")
        try:
            db_file = os.path.join(tmpdir, "cadence.db")
            iso_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
            IsoSession = async_sessionmaker(iso_engine, expire_on_commit=False)
            async with iso_engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            c_id = f"IRREG-{uuid.uuid4().hex[:8]}"
            t0 = datetime(2026, 9, 1, 0, 0, tzinfo=timezone.utc)
            async with IsoSession() as db:
                db.add(CycloneModel(id=c_id, name="IRREG", basin="IO", source="IMD", current_category="CS"))
                for i in range(8):
                    # 12h interval instead of 3h, and None pressure to verify 1000 hPa fallback doesn't crash
                    db.add(CycloneObservationModel(
                        cyclone_id=c_id,
                        timestamp=t0 + timedelta(hours=12 * i),
                        latitude=14.0 + i * 0.1,
                        longitude=84.0 + i * 0.1,
                        maximum_wind=65.0,
                        central_pressure=None,
                        source="IMD",
                    ))
                await db.commit()

                res = await orchestrator_service.generate_unified_forecast(
                    db=db,
                    req=UnifiedForecastRequest(cyclone_id=c_id),
                )
            await iso_engine.dispose()
            assert res.track_forecast is None
            assert res.provenance["track_forecast"] == "IRREGULAR_OBSERVATION_INTERVALS"
            assert any("3-hourly cadence" in w for w in res.warnings)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    import asyncio
    asyncio.run(_run())


# ==============================================================================
# PHASE 4: RAPID INTENSIFICATION CALIBRATION & MISSING WIND TESTS
# ==============================================================================


def test_phase4_ri_calibration_and_missing_wind():
    """RIPredictor outputs Platt-calibrated probabilities distinct from raw sigmoid, and missing wind skips RI."""
    ri = RIPredictor()
    ri.load()
    assert ri.is_loaded is True

    # Invalid inputs rejected
    assert ri.validate_input(torch.tensor([[0.5, 0.7, -0.1, 0.5]], dtype=torch.float32)) is False
    assert ri.validate_input(torch.tensor([[0.5, 0.7, float("nan"), 0.5]], dtype=torch.float32)) is False
    with pytest.raises(ValueError):
        ri.predict(torch.tensor([[0.5, 0.7, -0.1, 0.5]], dtype=torch.float32))

    # Valid input -> raw != calibrated & validation threshold respected
    out = ri.predict(torch.tensor([[15.0 / 30.0, (85.0 - 40.0) / 60.0, 50.0 / 150.0, 10.0 / 12.0]], dtype=torch.float32))
    assert out["calibration_status"] == "PLATT_SCALED_VAL_SET"
    assert out["decision_threshold"] == pytest.approx(CALIBRATED_DECISION_THRESHOLD)
    assert out["calibrated_probability"] == pytest.approx(out["ri_probability"])
    assert out["calibrated_probability"] != pytest.approx(out["raw_probability"])
    assert out["is_ri_expected"] == (out["calibrated_probability"] >= CALIBRATED_DECISION_THRESHOLD)
    assert PLATT_COEF == pytest.approx(0.783377) and PLATT_INTERCEPT == pytest.approx(-2.667954)

    # Orchestrator manual request with missing wind must skip RI without fabricated 45 kt default
    res = client.post(
        "/api/v1/ml/forecast",
        json={"cyclone_id": "NO-WIND-RI-TEST", "latitude": 15.0, "longitude": 85.0},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["rapid_intensification"] is None
    assert data["provenance"]["rapid_intensification"] == "MISSING_WIND_SPEED"
    assert any("observed wind speed" in w.lower() for w in data["warnings"])


# ==============================================================================
# PHASE 6 & 7: AI NODE ORCHESTRATION & DB PERSISTENCE ROLLBACK TESTS
# ==============================================================================


def test_phase6_ai_ml_prediction_node_valid_and_insufficient(monkeypatch):
    """ml_prediction_node executes verified PyTorch models on 8 valid 3h obs without calling track(None)."""
    import asyncio

    async def _run():
        tmpdir = tempfile.mkdtemp(prefix="shakti_ainode_")
        try:
            db_file = os.path.join(tmpdir, "ainode.db")
            iso_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
            IsoSession = async_sessionmaker(iso_engine, expire_on_commit=False)
            async with iso_engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            monkeypatch.setattr(ai_nodes, "AsyncSessionLocal", IsoSession)

            c_id = f"AINODE-{uuid.uuid4().hex[:8]}"
            t0 = datetime(2026, 10, 5, 0, 0, tzinfo=timezone.utc)
            async with IsoSession() as db:
                db.add(CycloneModel(id=c_id, name="TEST_AI", basin="IO", source="IMD", current_category="CS"))
                for i in range(8):
                    db.add(CycloneObservationModel(
                        cyclone_id=c_id,
                        timestamp=t0 + timedelta(hours=3 * i),
                        latitude=13.0 + i * 0.15,
                        longitude=85.0 - i * 0.1,
                        maximum_wind=75.0 + i * 2.0,
                        central_pressure=992.0 - i,
                        source="IMD",
                    ))
                await db.commit()

            state = {
                "detected_intent": "ml_prediction",
                "cyclone_data": {"cyclones": [{"id": c_id, "name": "TEST_AI"}]},
                "errors": [],
            }
            out_state = await ai_nodes.ml_prediction_node(state)
            ml_out = out_state["ml_outputs"]
            assert ml_out["center"]["status"] == "SATELLITE_UNAVAILABLE"
            assert ml_out["intensity"]["status"] == "PREDICTED"
            assert ml_out["rapid_intensification"]["status"] == "PREDICTED"
            assert ml_out["track"]["status"] == "PREDICTED"
            assert ml_out["track"]["horizons_hours"] == [6, 12, 24, 48]
            assert len(ml_out["track"]["forecast_track"]) == 4

            # Also verify < 8 observations yields INSUFFICIENT_OBSERVATIONS cleanly without crashing
            c_short = f"AISHORT-{uuid.uuid4().hex[:8]}"
            async with IsoSession() as db:
                db.add(CycloneModel(id=c_short, name="TEST_SHORT", basin="IO", source="IMD", current_category="D"))
                db.add(CycloneObservationModel(
                    cyclone_id=c_short,
                    timestamp=t0,
                    latitude=12.0,
                    longitude=84.0,
                    maximum_wind=40.0,
                    central_pressure=1000.0,
                    source="IMD",
                ))
                await db.commit()

            short_state = {
                "detected_intent": "ml_prediction",
                "cyclone_data": {"cyclones": [{"id": c_short, "name": "TEST_SHORT"}]},
                "errors": [],
            }
            out_short = await ai_nodes.ml_prediction_node(short_state)
            assert out_short["ml_outputs"]["track"]["status"] == "INSUFFICIENT_OBSERVATIONS"

            await iso_engine.dispose()
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    asyncio.run(_run())


def test_phase6_persist_prediction_record_rollback_on_commit_error():
    """_persist_prediction_record must rollback cleanly and return 'FAILED' rather than raising or leaving dirty tx."""
    import asyncio

    async def _run():
        tmpdir = tempfile.mkdtemp(prefix="shakti_persist_")
        try:
            db_file = os.path.join(tmpdir, "persist.db")
            iso_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
            IsoSession = async_sessionmaker(iso_engine, expire_on_commit=False)
            async with iso_engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            c_id = "PERSIST-STORM-01"
            async with IsoSession() as db:
                db.add(CycloneModel(id=c_id, name="PERSIST_TEST", basin="IO", source="IMD", current_category="CS"))
                db.add(ModelRegistryModel(model_name="IntensityEstimation-v1", version="1.0.0", task="INTENSITY", framework="PyTorch"))
                await db.commit()

                # Force an exception inside child builder to verify rollback + FAILED status
                def broken_children(_pred_id):
                    raise RuntimeError("Simulated DB flush/child failure")

                status = await _persist_prediction_record(
                    db=db,
                    cyclone_id=c_id,
                    model_name="IntensityEstimation-v1",
                    pred_type="INTENSITY",
                    pred_ts=datetime.now(timezone.utc),
                    build_children=broken_children,
                )
                assert status == "FAILED"
                # Session must remain usable after rollback
                st = await db.get(CycloneModel, c_id)
                assert st is not None

            await iso_engine.dispose()
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    asyncio.run(_run())
