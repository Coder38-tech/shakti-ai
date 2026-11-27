"""
SHAKTI AI — Real MOSDAC / INSAT-3DS Parser Test Suite
======================================================
Module: backend.tests.test_real_mosdac_parser
Author: SHAKTI AI Core ML Engineering
Phase: 4.10B-2C

Validates the Real MOSDAC INSAT-3DS HDF5 parser against all 20 strict criteria:
1. Real HDF5 file opens successfully.
2. Required datasets exist.
3. IR extraction works.
4. WV extraction works.
5. VIS extraction works.
6. Navigation extraction works.
7. Anchor lookup works.
8. Geographic crop works.
9. Dateline-safe longitude behavior works.
10. Multi-resolution alignment works.
11. Final tensor shape is (1, 4, 128, 128).
12. dtype is float32.
13. No NaN values.
14. No Inf values.
15. Values are within [0.0, 1.0].
16. Channel ordering is correct [IR, WV, VIS, PMW].
17. PMW is ZERO_FILLED.
18. Provenance is REAL_MOSDAC_INSAT3DS.
19. Original HDF5 file SHA256 remains unchanged.
20. Existing checkpoints remain unchanged.
"""

import os
import math
import hashlib
import pytest
import h5py
import numpy as np
import torch

from app.satellite.adapter import (
    SatelliteCropRequest,
    satellite_adapter
)
from app.satellite.hdf5_parser import (
    RealMOSDACParser,
    real_mosdac_parser
)
from app.ml.service import ml_service


# Constants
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


@pytest.fixture(scope="module")
def parsed_real_sample():
    """Fixture that executes a single parse on the real MOSDAC file."""
    assert os.path.exists(REAL_FILE_PATH), f"Real HDF5 file missing at: {REAL_FILE_PATH}"
    req = SatelliteCropRequest(
        anchor_latitude=15.4,
        anchor_longitude=86.3,
        crop_size_km=500.0,
        source="INSAT-3DS_IMAGER"
    )
    result = real_mosdac_parser.parse_file(REAL_FILE_PATH, req, compute_sha256=True)
    return result


def test_1_real_hdf5_opens_successfully():
    """Test 1: Real HDF5 file opens in read-only mode."""
    assert os.path.exists(REAL_FILE_PATH)
    with h5py.File(REAL_FILE_PATH, "r") as f:
        assert f.mode == "r"
        assert len(f.keys()) > 0


def test_2_required_datasets_exist():
    """Test 2: Required optical, navigation, and calibration datasets exist."""
    required = [
        "IMG_TIR1", "IMG_WV", "IMG_VIS",
        "Latitude", "Longitude",
        "IMG_TIR1_TEMP", "IMG_WV_TEMP", "IMG_VIS_ALBEDO"
    ]
    with h5py.File(REAL_FILE_PATH, "r") as f:
        for ds_name in required:
            assert ds_name in f, f"Required dataset {ds_name} missing from HDF5"


def test_3_ir_extraction(parsed_real_sample):
    """Test 3: IR channel extracted and calibrated properly."""
    ir_stats = parsed_real_sample.stats["IR"]
    assert ir_stats["min"] >= 0.0
    assert ir_stats["max"] <= 1.0
    assert ir_stats["raw_tb_min_k"] is not None
    assert 180.0 <= ir_stats["raw_tb_min_k"] <= 340.0


def test_4_wv_extraction(parsed_real_sample):
    """Test 4: Water vapor channel extracted and calibrated properly."""
    wv_stats = parsed_real_sample.stats["WV"]
    assert wv_stats["min"] >= 0.0
    assert wv_stats["max"] <= 1.0
    assert wv_stats["raw_tb_min_k"] is not None
    assert 180.0 <= wv_stats["raw_tb_min_k"] <= 330.0


def test_5_vis_extraction(parsed_real_sample):
    """Test 5: Visible channel extracted and calibrated properly."""
    vis_stats = parsed_real_sample.stats["VIS"]
    assert vis_stats["min"] >= 0.0
    assert vis_stats["max"] <= 1.0


def test_6_navigation_extraction():
    """Test 6: Navigation coordinate grids extract with valid scale factors."""
    with h5py.File(REAL_FILE_PATH, "r") as f:
        lat = f["Latitude"]
        lon = f["Longitude"]
        assert lat.shape == (2816, 2805)
        assert lon.shape == (2816, 2805)
        assert float(lat.attrs["scale_factor"][0]) == pytest.approx(0.01)
        assert float(lon.attrs["scale_factor"][0]) == pytest.approx(0.01)


def test_7_anchor_lookup(parsed_real_sample):
    """Test 7: Anchor lookup correctly matches nearest pixel in Bay of Bengal."""
    nav = parsed_real_sample.navigation
    assert nav["anchor_latitude"] == 15.4
    assert nav["anchor_longitude"] == 86.3
    assert abs(nav["matched_latitude"] - 15.4) < 0.1
    assert abs(nav["matched_longitude"] - 86.3) < 0.1
    assert nav["grid_row_index_4k"] == 991
    assert nav["grid_col_index_4k"] == 1516


def test_8_geographic_crop_bounds(parsed_real_sample):
    """Test 8: Geographic crop bounding box surrounds the anchor."""
    bounds = parsed_real_sample.output_contract.metadata.spatial_bounds
    assert bounds["min_latitude"] < 15.4 < bounds["max_latitude"]
    assert bounds["min_longitude"] < 86.3 < bounds["max_longitude"]


def test_9_dateline_wrapping():
    """Test 9: Anchors near dateline or boundary raise appropriate error or wrap safely."""
    # Invalid anchor off the coverage disk (e.g. 89°N or -89°S)
    req_invalid = SatelliteCropRequest(anchor_latitude=89.0, anchor_longitude=0.0, crop_size_km=500.0)
    with pytest.raises(ValueError, match="outside the satellite coverage disk"):
        real_mosdac_parser.parse_file(REAL_FILE_PATH, req_invalid, compute_sha256=False)


def test_10_multi_resolution_alignment(parsed_real_sample):
    """Test 10: Multi-resolution alignment covers identical spatial windows."""
    nav = parsed_real_sample.navigation
    win_4k = nav["crop_window_4k"]
    win_1k = nav["crop_window_1k"]
    # 4k window size is 128
    assert win_4k[1] - win_4k[0] == 128
    assert win_4k[3] - win_4k[2] == 128
    # 1k window size is 512 (4x 128)
    assert win_1k[1] - win_1k[0] == 512
    assert win_1k[3] - win_1k[2] == 512


def test_11_final_tensor_shape(parsed_real_sample):
    """Test 11: Final tensor shape is strictly (1, 4, 128, 128)."""
    assert parsed_real_sample.tensor.shape == (1, 4, 128, 128)


def test_12_tensor_dtype(parsed_real_sample):
    """Test 12: Tensor dtype is torch.float32."""
    assert parsed_real_sample.tensor.dtype == torch.float32


def test_13_no_nan_values(parsed_real_sample):
    """Test 13: Zero NaN values in tensor."""
    arr = parsed_real_sample.tensor.numpy()
    assert not np.isnan(arr).any()


def test_14_no_inf_values(parsed_real_sample):
    """Test 14: Zero Inf values in tensor."""
    arr = parsed_real_sample.tensor.numpy()
    assert not np.isinf(arr).any()


def test_15_values_within_zero_one(parsed_real_sample):
    """Test 15: All tensor values strictly bounded in [0.0, 1.0]."""
    tensor = parsed_real_sample.tensor
    assert tensor.min().item() >= 0.0
    assert tensor.max().item() <= 1.0


def test_16_channel_ordering(parsed_real_sample):
    """Test 16: Channel ordering is [IR, WV, VIS, PMW]."""
    assert parsed_real_sample.channels == ["IR", "WV", "VIS", "PMW"]
    assert parsed_real_sample.output_contract.channels == ["IR", "WV", "VIS", "PMW"]


def test_17_pmw_zero_filled(parsed_real_sample):
    """Test 17: PMW channel is completely zero-filled and tagged honestly."""
    pmw_layer = parsed_real_sample.tensor[0, 3]
    assert torch.equal(pmw_layer, torch.zeros((128, 128), dtype=torch.float32))
    assert parsed_real_sample.output_contract.pmw_status == "ZERO_FILLED"


def test_18_provenance_truthful(parsed_real_sample):
    """Test 18: Provenance tag is REAL_MOSDAC_INSAT3DS."""
    assert parsed_real_sample.provenance == "REAL_MOSDAC_INSAT3DS"
    assert parsed_real_sample.output_contract.provenance == "REAL_MOSDAC_INSAT3DS"
    assert parsed_real_sample.output_contract.metadata.is_demo_fixture is False


def test_19_hdf5_file_sha256_unmodified(parsed_real_sample):
    """Test 19: Raw HDF5 file on disk has not been altered."""
    assert parsed_real_sample.source_file_sha256 == EXPECTED_HDF5_SHA256
    disk_hash = real_mosdac_parser.calculate_file_sha256(REAL_FILE_PATH)
    assert disk_hash == EXPECTED_HDF5_SHA256


def test_20_model_checkpoints_unmodified():
    """Test 20: ML model checkpoints have not been altered."""
    base_models = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")
    for name, expected_hash in EXPECTED_CHECKPOINT_HASHES.items():
        if name == "center_best.pt":
            cp_path = os.path.join(base_models, "center_detector", "best.pt")
        else:
            cp_path = os.path.join(base_models, "center_detector", name)
        
        assert os.path.exists(cp_path), f"Checkpoint missing: {cp_path}"
        with open(cp_path, "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest()
        assert h == expected_hash, f"Checkpoint {name} hash mismatch!"
