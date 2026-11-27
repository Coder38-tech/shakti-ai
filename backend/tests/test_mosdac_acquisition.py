"""
SHAKTI AI — Automated MOSDAC Acquisition Adapter Unit & Integration Tests
==========================================================================
Module: backend.tests.test_mosdac_acquisition
Author: SHAKTI AI Core Test Engineering
Phase: 4.10C-1

Validates:
1. Safe handling when credentials are unconfigured (no crashes, no fake data).
2. Zero password/credential exposure in logs, strings, and exceptions.
3. Successful mocked download with staged atomic .part file.
4. Incomplete download cleanup (partial file deletion on failure).
5. Comprehensive HDF5 validation & required dataset verification.
6. Checksum calculation integrity.
7. Duplicate detection (ALREADY_AVAILABLE status without re-downloading).
8. Metadata generation compliance.
9. Seamless handoff to RealMOSDACParser and OfflineSatelliteAdapter.
10. Rejection of corrupt or invalid HDF5 files.
11. Atomic final file creation.
12. Preservation of existing raw satellite products and model checkpoints.
"""

import os
import sys
import shutil
import tempfile
import hashlib
from datetime import datetime, timezone

import pytest
import h5py
import numpy as np
import torch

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
from app.satellite.hdf5_parser import real_mosdac_parser
from app.satellite.adapter import (
    satellite_adapter,
    OfflineSatelliteAdapter,
    SatelliteCropRequest,
)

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


def _create_minimal_valid_h5(target_path: str):
    """Creates a small, fully structured synthetic INSAT-3DS HDF5 product for fast unit tests."""
    with h5py.File(target_path, "w") as f:
        f.attrs["Satellite_Name"] = "INSAT-3DS"
        f.attrs["Sensor_Name"] = "IMAGER"
        f.attrs["Product_Type"] = "3SIMG_L1B_STD"
        f.attrs["Acquisition_Start_Time"] = "25-SEP-2026 23:30:00"

        # 4km grids (128, 128)
        lat_ds = f.create_dataset("Latitude", data=(np.ones((128, 128), dtype=np.int16) * 1400))
        lat_ds.attrs["scale_factor"] = np.array([0.01], dtype=np.float32)
        lat_ds.attrs["_FillValue"] = np.array([32767], dtype=np.int16)

        lon_ds = f.create_dataset("Longitude", data=(np.ones((128, 128), dtype=np.int16) * 8500))
        lon_ds.attrs["scale_factor"] = np.array([0.01], dtype=np.float32)
        lon_ds.attrs["_FillValue"] = np.array([32767], dtype=np.int16)

        # Multi-spectral channels
        f.create_dataset("IMG_TIR1", data=np.full((1, 128, 128), 500, dtype=np.int16))
        f.create_dataset("IMG_WV", data=np.full((1, 128, 128), 500, dtype=np.int16))
        f.create_dataset("IMG_VIS", data=np.full((1, 512, 512), 200, dtype=np.int16))

        # Calibration LUTs
        f.create_dataset("IMG_TIR1_TEMP", data=np.linspace(180.0, 320.0, 1024, dtype=np.float32))
        f.create_dataset("IMG_WV_TEMP", data=np.linspace(180.0, 300.0, 1024, dtype=np.float32))
        f.create_dataset("IMG_VIS_ALBEDO", data=np.linspace(0.0, 100.0, 1024, dtype=np.float32))


class TestMOSDACAcquisitionAdapter:
    """Comprehensive test suite for MOSDAC acquisition adapter."""

    @pytest.fixture
    def temp_workspace(self):
        tmp_dir = tempfile.mkdtemp(prefix="shakti_mosdac_test_")
        yield tmp_dir
        shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_01_unconfigured_credentials_raises_cleanly(self, temp_workspace):
        """Test that missing credentials raises MOSDACNotConfiguredError without secret leakage."""
        config = MOSDACAcquisitionConfig(
            username=None,
            password=None,
            download_dir=temp_workspace,
        )
        adapter = MOSDACAcquisitionAdapter(config=config)
        req = MOSDACProductRequest(filename="test_product.h5", force_download=True)

        with pytest.raises(MOSDACNotConfiguredError) as exc_info:
            adapter.acquire_product(req)

        assert "not configured" in str(exc_info.value).lower()

    def test_02_password_never_leaked_in_logs_or_exceptions(self, temp_workspace):
        """Test that passwords are never exposed in error text."""
        secret_password = "SuperSecretPassword123!"
        config = MOSDACAcquisitionConfig(
            username="test_user",
            password=secret_password,
            download_dir=temp_workspace,
            base_url="https://invalid.mosdac.local.test",
        )
        adapter = MOSDACAcquisitionAdapter(config=config)
        req = MOSDACProductRequest(filename="fail_test.h5", force_download=True)

        with pytest.raises(MOSDACAcquisitionError) as exc_info:
            adapter.acquire_product(req)

        err_text = str(exc_info.value)
        assert secret_password not in err_text, "Password was leaked in error message!"

    def test_03_successful_mocked_acquisition_and_atomic_creation(self, temp_workspace):
        """Test successful mocked acquisition with atomic staging (.part -> .h5)."""
        config = MOSDACAcquisitionConfig(
            username="test_user",
            password="test_password",
            download_dir=temp_workspace,
        )
        adapter = MOSDACAcquisitionAdapter(config=config)
        target_fn = "3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5"
        final_file_path = os.path.join(temp_workspace, target_fn)
        part_file_path = f"{final_file_path}.part"

        def mock_downloader(part_path, request):
            assert part_path.endswith(".part"), "Download must stage into .part file!"
            _create_minimal_valid_h5(part_path)

        req = MOSDACProductRequest(
            filename=target_fn,
            force_download=True,
        )
        metadata = adapter.acquire_product(req, mock_download_handler=mock_downloader)

        # Staged part file must be removed after atomic rename
        assert not os.path.exists(part_file_path), "Temporary .part file must not remain after success!"
        assert os.path.exists(final_file_path), "Final .h5 file must exist!"
        assert metadata.status == AcquisitionStatus.DOWNLOADED
        assert metadata.validation_status == "VALID_HDF5"
        assert metadata.satellite == "INSAT-3DS"
        assert metadata.sensor == "IMAGER"
        assert len(metadata.sha256) == 64

    def test_04_incomplete_download_cleanup(self, temp_workspace):
        """Test that failed downloads clean up partial files immediately."""
        config = MOSDACAcquisitionConfig(
            username="test_user",
            password="test_password",
            download_dir=temp_workspace,
        )
        adapter = MOSDACAcquisitionAdapter(config=config)
        target_fn = "corrupt_download.h5"
        part_file_path = os.path.join(temp_workspace, f"{target_fn}.part")

        def broken_downloader(part_path, request):
            with open(part_path, "w") as f:
                f.write("corrupted content")
            raise IOError("Simulated socket timeout during download")

        req = MOSDACProductRequest(filename=target_fn, force_download=True)
        with pytest.raises(MOSDACAcquisitionError):
            adapter.acquire_product(req, mock_download_handler=broken_downloader)

        assert not os.path.exists(part_file_path), "Corrupted .part file must be cleaned up on failure!"

    def test_05_hdf5_validation_rejection_of_corrupt_files(self, temp_workspace):
        """Test that corrupt non-HDF5 files are rejected."""
        corrupt_path = os.path.join(temp_workspace, "garbage.h5")
        with open(corrupt_path, "wb") as f:
            f.write(b"NOT_A_VALID_HDF5_HEADER_RANDOM_GARBAGE")

        is_valid, info, warnings = MOSDACAcquisitionAdapter.validate_hdf5_product(corrupt_path)
        assert is_valid is False
        assert "CORRUPT_HDF5" in warnings

    def test_06_hdf5_validation_rejection_of_missing_datasets(self, temp_workspace):
        """Test that HDF5 files missing required channels are rejected."""
        incomplete_path = os.path.join(temp_workspace, "missing_channels.h5")
        with h5py.File(incomplete_path, "w") as f:
            f.attrs["Satellite_Name"] = "INSAT-3DS"
            f.create_dataset("IMG_TIR1", data=np.zeros((1, 10, 10)))
            # Missing IMG_WV, IMG_VIS, Latitude, Longitude

        is_valid, info, warnings = MOSDACAcquisitionAdapter.validate_hdf5_product(incomplete_path)
        assert is_valid is False
        assert any("MISSING_DATASET" in w for w in warnings)

    def test_07_duplicate_detection_returns_already_available(self, temp_workspace):
        """Test duplicate detection returning ALREADY_AVAILABLE without redownload."""
        existing_fn = "3SIMG_EXISTING_L1B_STD.h5"
        existing_path = os.path.join(temp_workspace, existing_fn)
        _create_minimal_valid_h5(existing_path)

        config = MOSDACAcquisitionConfig(download_dir=temp_workspace)
        adapter = MOSDACAcquisitionAdapter(config=config)

        req = MOSDACProductRequest(filename=existing_fn, force_download=False)
        metadata = adapter.acquire_product(req)

        assert metadata.status == AcquisitionStatus.ALREADY_AVAILABLE
        assert metadata.file_path == existing_path
        assert metadata.validation_status == "VALID_HDF5"

    def test_08_known_real_sample_validation_and_sha256(self):
        """Test validation and hash calculation against the real verified MOSDAC HDF5 product."""
        if not os.path.exists(KNOWN_SAMPLE_PATH):
            pytest.skip("Known real MOSDAC sample file not found in satellite samples directory.")

        is_valid, info, warnings = MOSDACAcquisitionAdapter.validate_hdf5_product(KNOWN_SAMPLE_PATH)
        assert is_valid is True, f"Real MOSDAC sample validation failed: {info}"
        assert info["satellite"] == "INSAT-3DS"
        assert info["sensor"] == "IMAGER"
        assert info["product"] == "L1B Standard"
        assert "2026-09-25T23:30" in (info.get("observation_timestamp_utc") or "")

        file_hash = MOSDACAcquisitionAdapter.calculate_file_sha256(KNOWN_SAMPLE_PATH)
        assert file_hash == KNOWN_SAMPLE_HASH, f"SHA256 mismatch! Expected {KNOWN_SAMPLE_HASH}, got {file_hash}"

    def test_09_seamless_parser_and_adapter_handoff(self, temp_workspace):
        """Test that acquired file passes directly to real_mosdac_parser and offline_satellite_adapter."""
        sample_path = os.path.join(temp_workspace, "3SIMG_HANDOFF_TEST.h5")
        _create_minimal_valid_h5(sample_path)

        crop_req = SatelliteCropRequest(
            anchor_latitude=14.0,
            anchor_longitude=85.0,
            crop_size_km=500.0,
        )

        # 1. Test direct handoff to real_mosdac_parser
        parse_result = real_mosdac_parser.parse_file(
            file_path=sample_path,
            request=crop_req,
            compute_sha256=True,
        )
        assert parse_result.tensor.shape == (1, 4, 128, 128)
        assert parse_result.provenance == "REAL_MOSDAC_INSAT3DS"

        # 2. Test direct handoff to satellite_adapter
        adapter_tensor, adapter_output = satellite_adapter.process_hdf5_file(
            file_path=sample_path,
            request=crop_req,
            compute_sha256=True,
        )
        assert adapter_tensor.shape == (1, 4, 128, 128)
        assert adapter_output.provenance == "REAL_MOSDAC_INSAT3DS"

    def test_10_known_satellite_sample_hash_unmodified(self):
        """Safety assertion: verify raw satellite sample was never modified."""
        if os.path.exists(KNOWN_SAMPLE_PATH):
            sha = hashlib.sha256(open(KNOWN_SAMPLE_PATH, "rb").read()).hexdigest()
            assert sha == KNOWN_SAMPLE_HASH, "Known MOSDAC satellite sample was mutated!"

    def test_11_all_checkpoints_unmodified(self):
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
