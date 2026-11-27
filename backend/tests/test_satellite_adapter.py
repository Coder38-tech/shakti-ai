"""
SHAKTI AI — Offline Satellite Adapter Test Suite
=================================================
Module: backend.tests.test_satellite_adapter
Author: SHAKTI AI Core ML Engineering
Phase: 4.10B-1

Validates the offline satellite adapter against all requirements:
1. Tensor shape (1, 4, 128, 128)
2. Explicit channel ordering (IR, WV, VIS, PMW)
3. Radiometric normalization [0.0, 1.0]
4. NaN/Inf sanitization
5. Geographic crop windowing
6. Dateline / longitude boundary handling
7. Missing PMW zero-filling & honest metadata tracking
8. Observed PMW tracking
9. Compatibility with AnchoredCenterDetector
10. Checkpoint hash immutability
"""

import os
import math
import hashlib
import numpy as np
import torch
import pytest

from app.satellite.adapter import (
    OfflineSatelliteAdapter,
    SatelliteCropRequest,
    SatelliteAdapterOutput,
    satellite_adapter
)
from app.ml.service import ml_service


# Expected baseline checkpoint hashes
EXPECTED_CHECKPOINT_HASHES = {
    "anchored_best_candidate.pt": "19876f9f6a4c510fd0ba01bfc5265ad7f9bb02487a0eddcd99865d39565eabbd",
    "center_best.pt": "56d075e2d255e0d08c53b241b2313bce99d29aa9f6b8c556b835eb3a646c9667",
    "intensity_best.pt": "1d43bdf71bedcdb649629b854ea7451c8a439c3bd5f01650b3ffa89f55fce02f",
    "ri_best.pt": "1501b3de4e56a2a1f69c10d7879f1daed41b96145ce6f4307f11b0b88513e1df",
    "track_best.pt": "cda673b6b4bb47401dc7addd19aeb64ad7083f6ee5804a320c3f3b151d61c78f",
}


def test_adapter_tensor_shape_and_dtype():
    """Test 1: Adapter outputs exactly (1, 4, 128, 128) float32 tensor."""
    adapter = OfflineSatelliteAdapter()
    channels, meta = adapter.create_deterministic_test_fixture(anchor_lat=14.5, anchor_lon=86.2)
    req = SatelliteCropRequest(anchor_latitude=14.5, anchor_longitude=86.2, crop_size_km=500.0)

    tensor, out = adapter.process_raw_channels(channels, req, meta, is_demo=True)

    assert isinstance(tensor, torch.Tensor)
    assert tensor.shape == (1, 4, 128, 128)
    assert tensor.dtype == torch.float32
    assert isinstance(out, SatelliteAdapterOutput)
    assert out.channels == ["IR", "WV", "VIS", "PMW"]


def test_adapter_channel_ordering():
    """Test 2: Channel order is explicitly [0: IR, 1: WV, 2: VIS, 3: PMW]."""
    adapter = OfflineSatelliteAdapter()
    
    # Create distinctive channels with known constant values
    ir_val, wv_val, vis_val, pmw_val = 50.0, 100.0, 150.0, 200.0
    channels = {
        "IR": np.full((64, 64), ir_val, dtype=np.float32),
        "WV": np.full((64, 64), wv_val, dtype=np.float32),
        "VIS": np.full((64, 64), vis_val, dtype=np.float32),
        "PMW": np.full((64, 64), pmw_val, dtype=np.float32),
    }
    req = SatelliteCropRequest(anchor_latitude=12.0, anchor_longitude=88.0)

    tensor, out = adapter.process_raw_channels(channels, req)

    # Check normalized values (val / 255.0)
    assert torch.isclose(tensor[0, 0, 64, 64], torch.tensor(ir_val / 255.0), atol=1e-3)
    assert torch.isclose(tensor[0, 1, 64, 64], torch.tensor(wv_val / 255.0), atol=1e-3)
    assert torch.isclose(tensor[0, 2, 64, 64], torch.tensor(vis_val / 255.0), atol=1e-3)
    assert torch.isclose(tensor[0, 3, 64, 64], torch.tensor(pmw_val / 255.0), atol=1e-3)
    assert out.pmw_status == "OBSERVED"


def test_adapter_normalization_range():
    """Test 3: Output tensor pixel values are strictly clamped in [0.0, 1.0]."""
    adapter = OfflineSatelliteAdapter()
    channels = {
        "IR": np.random.uniform(0.0, 300.0, (100, 100)).astype(np.float32),
        "WV": np.random.uniform(-50.0, 255.0, (100, 100)).astype(np.float32),
        "VIS": np.random.uniform(0.0, 255.0, (100, 100)).astype(np.float32),
    }
    req = SatelliteCropRequest(anchor_latitude=10.0, anchor_longitude=80.0)

    tensor, out = adapter.process_raw_channels(channels, req)

    assert tensor.min().item() >= 0.0
    assert tensor.max().item() <= 1.0


def test_adapter_nan_inf_sanitization():
    """Test 4: NaNs and Infs in raw data are sanitized cleanly."""
    adapter = OfflineSatelliteAdapter()
    dirty_ir = np.full((50, 50), 120.0, dtype=np.float32)
    dirty_ir[10:20, 10:20] = np.nan
    dirty_ir[30:40, 30:40] = np.inf
    dirty_ir[40:45, 40:45] = -np.inf

    channels = {
        "IR": dirty_ir,
        "WV": np.full((50, 50), 100.0, dtype=np.float32),
        "VIS": np.full((50, 50), 80.0, dtype=np.float32),
    }
    req = SatelliteCropRequest(anchor_latitude=16.0, anchor_longitude=68.0)

    tensor, out = adapter.process_raw_channels(channels, req)

    assert not torch.isnan(tensor).any()
    assert not torch.isinf(tensor).any()


def test_adapter_missing_pmw_zero_filled():
    """Test 5: Missing PMW is zero-filled with honest pmw_status='ZERO_FILLED'."""
    adapter = OfflineSatelliteAdapter()
    channels = {
        "IR": np.full((64, 64), 100.0, dtype=np.float32),
        "WV": np.full((64, 64), 100.0, dtype=np.float32),
        "VIS": np.full((64, 64), 100.0, dtype=np.float32),
        # PMW intentionally omitted (INSAT scenario)
    }
    req = SatelliteCropRequest(anchor_latitude=18.0, anchor_longitude=87.0)

    tensor, out = adapter.process_raw_channels(channels, req)

    assert out.pmw_status == "ZERO_FILLED"
    assert torch.equal(tensor[0, 3], torch.zeros(128, 128))
    assert any("PMW" in w for w in out.warnings)


def test_adapter_geospatial_crop_bounds():
    """Test 6: Bounding box calculation adheres to geographic anchor."""
    adapter = OfflineSatelliteAdapter()
    channels, meta = adapter.create_deterministic_test_fixture(anchor_lat=15.0, anchor_lon=85.0)
    req = SatelliteCropRequest(anchor_latitude=15.0, anchor_longitude=85.0, crop_size_km=500.0)

    tensor, out = adapter.process_raw_channels(channels, req, meta)

    bounds = out.metadata.spatial_bounds
    assert bounds["min_latitude"] < 15.0 < bounds["max_latitude"]
    assert bounds["min_longitude"] < 85.0 < bounds["max_longitude"]
    assert math.isclose(out.anchor_latitude, 15.0, rel_tol=1e-3)
    assert math.isclose(out.anchor_longitude, 85.0, rel_tol=1e-3)


def test_adapter_dateline_wrapping():
    """Test 7: Longitude near dateline wraps correctly within [-180, 180]."""
    adapter = OfflineSatelliteAdapter()
    channels, meta = adapter.create_deterministic_test_fixture(anchor_lat=10.0, anchor_lon=179.0)
    req = SatelliteCropRequest(anchor_latitude=10.0, anchor_longitude=179.0, crop_size_km=500.0)

    tensor, out = adapter.process_raw_channels(channels, req, meta)

    bounds = out.metadata.spatial_bounds
    assert -180.0 <= bounds["min_longitude"] <= 180.0
    assert -180.0 <= bounds["max_longitude"] <= 180.0


def test_adapter_center_detector_inference():
    """Test 8: Output tensor is directly ingestible by AnchoredCenterDetector."""
    adapter = OfflineSatelliteAdapter()
    channels, meta = adapter.create_deterministic_test_fixture(anchor_lat=14.8, anchor_lon=86.1)
    req = SatelliteCropRequest(anchor_latitude=14.8, anchor_longitude=86.1, crop_size_km=500.0)

    tensor, out = adapter.process_raw_channels(channels, req, meta, is_demo=True)

    # Ingest directly into AnchoredCenterDetector
    pred = ml_service.get_center_detection(
        image_tensor=tensor,
        prev_lat=14.0,
        prev_lon=85.5,
        delta_time_hours=3.0
    )

    assert "predicted_latitude" in pred
    assert "predicted_longitude" in pred
    assert "delta_latitude" in pred
    assert "delta_longitude" in pred
    assert -90.0 <= pred["predicted_latitude"] <= 90.0
    assert -180.0 <= pred["predicted_longitude"] <= 180.0


def test_checkpoint_immutability():
    """Test 9: ML model checkpoints have not been altered or replaced."""
    base_models = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")
    
    anchored_path = os.path.join(base_models, "center_detector", "anchored_best_candidate.pt")
    with open(anchored_path, "rb") as f:
        anchored_hash = hashlib.sha256(f.read()).hexdigest()
    assert anchored_hash == EXPECTED_CHECKPOINT_HASHES["anchored_best_candidate.pt"], "anchored_best_candidate.pt checkpoint was modified!"

    center_best_path = os.path.join(base_models, "center_detector", "best.pt")
    with open(center_best_path, "rb") as f:
        center_best_hash = hashlib.sha256(f.read()).hexdigest()
    assert center_best_hash == EXPECTED_CHECKPOINT_HASHES["center_best.pt"], "center_detector/best.pt checkpoint was modified!"
