"""
SHAKTI AI — Real MOSDAC / INSAT-3DS HDF5 Satellite Parser
==========================================================
Module: backend.app.satellite.hdf5_parser
Author: SHAKTI AI Core ML Engineering
Phase: 4.10B-2C

Parses real MOSDAC INSAT-3DS L1B Standard HDF5 satellite products,
performing calibrated multi-spectral extraction, anchor-based geographic
windowing, multi-resolution spatial co-registration, PMW contract zero-filling,
and deterministic radiometric normalization into model-ready tensors (1, 4, 128, 128).

Design Principles:
1. Strict read-only access — never modifies or re-writes raw HDF5 files.
2. Verified database anchor centering — no ungrounded storm location inference.
3. Multi-resolution geographic alignment — exact spatial footprint across 4km (IR/WV) and 1km (VIS).
4. Physical calibration LUT application — brightness temperature (K) and albedo (%) before normalization.
5. Truthful PMW contract handling — zero-filled for geostationary payloads with explicit provenance.
6. Finite and bounded tensor outputs — strictly [0.0, 1.0] float32.
"""

import os
import time
import math
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple, Union

import h5py
import numpy as np
import torch
import torch.nn.functional as F
from pydantic import BaseModel, Field

from app.satellite.adapter import (
    SatelliteCropRequest,
    SatelliteAdapterOutput,
    SatelliteRasterMetadata,
)


class RealMOSDACParseResult(BaseModel):
    """Result object encapsulating the parsed tensor and comprehensive provenance."""
    channels: List[str] = ["IR", "WV", "VIS", "PMW"]
    tensor: Any = Field(..., description="PyTorch tensor of shape (1, 4, 128, 128) float32")
    output_contract: SatelliteAdapterOutput
    stats: Dict[str, Any]
    navigation: Dict[str, Any]
    source_file_sha256: str
    provenance: str = "REAL_MOSDAC_INSAT3DS"
    warnings: List[str]

    model_config = {"arbitrary_types_allowed": True}


class RealMOSDACParser:
    """
    Parser for INSAT-3DS L1B standard full-disk HDF5 satellite products.
    """

    CHANNEL_ORDER: List[str] = ["IR", "WV", "VIS", "PMW"]
    TARGET_HEIGHT: int = 128
    TARGET_WIDTH: int = 128

    # Physical calibration bounds for normalization
    IR_MIN_TEMP_K: float = 180.0
    IR_MAX_TEMP_K: float = 340.0

    WV_MIN_TEMP_K: float = 180.0
    WV_MAX_TEMP_K: float = 330.0

    VIS_MIN_ALBEDO_PCT: float = 0.0
    VIS_MAX_ALBEDO_PCT: float = 100.0

    def calculate_file_sha256(self, file_path: str) -> str:
        """Calculates SHA256 checksum of the HDF5 file."""
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(1024 * 1024):
                sha256.update(chunk)
        return sha256.hexdigest()

    def parse_file(
        self,
        file_path: str,
        request: SatelliteCropRequest,
        compute_sha256: bool = True
    ) -> RealMOSDACParseResult:
        """
        Parses a real MOSDAC INSAT-3DS HDF5 file around a verified geographic anchor.

        Args:
            file_path: Path to the .h5 satellite file.
            request: SatelliteCropRequest containing verified anchor coordinates.
            compute_sha256: If True, computes SHA256 hash of the input file.

        Returns:
            RealMOSDACParseResult containing the (1, 4, 128, 128) float32 tensor and metadata.
        """
        start_time = time.perf_counter()
        warnings: List[str] = []

        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Real satellite file not found: {file_path}")

        file_sha256 = self.calculate_file_sha256(file_path) if compute_sha256 else "UNCOMPUTED"

        anchor_lat = request.anchor_latitude
        anchor_lon = request.anchor_longitude

        if not (-90.0 <= anchor_lat <= 90.0 and -180.0 <= anchor_lon <= 180.0):
            raise ValueError(f"Invalid anchor coordinates: ({anchor_lat}, {anchor_lon})")

        with h5py.File(file_path, "r") as h5f:
            # 1. Inspect and Extract Root Metadata
            sat_name = h5f.attrs.get("Satellite_Name", b"INSAT-3DS")
            if isinstance(sat_name, bytes):
                sat_name = sat_name.decode("utf-8")

            sensor_name = h5f.attrs.get("Sensor_Name", b"IMAGER")
            if isinstance(sensor_name, bytes):
                sensor_name = sensor_name.decode("utf-8")

            acq_start = h5f.attrs.get("Acquisition_Start_Time", b"")
            if isinstance(acq_start, bytes):
                acq_start = acq_start.decode("utf-8")

            # 2. Extract Navigation Grids
            if "Latitude" not in h5f or "Longitude" not in h5f:
                raise KeyError("Navigation datasets /Latitude or /Longitude missing from HDF5 file.")

            lat_ds = h5f["Latitude"]
            lon_ds = h5f["Longitude"]

            lat_scale = float(lat_ds.attrs.get("scale_factor", [0.01])[0])
            lon_scale = float(lon_ds.attrs.get("scale_factor", [0.01])[0])
            lat_fill = int(lat_ds.attrs.get("_FillValue", [32767])[0])
            lon_fill = int(lon_ds.attrs.get("_FillValue", [32767])[0])

            lat_grid_raw = lat_ds[:]
            lon_grid_raw = lon_ds[:]

            valid_mask = (lat_grid_raw != lat_fill) & (lon_grid_raw != lon_fill)
            if not np.any(valid_mask):
                raise ValueError("No valid geographic pixels found in Latitude/Longitude grids.")

            lat_deg = np.where(valid_mask, lat_grid_raw * lat_scale, 1e6)
            lon_deg = np.where(valid_mask, lon_grid_raw * lon_scale, 1e6)

            # 3. Locate Nearest Pixel in 4km Navigation Grid
            dlat = lat_deg - anchor_lat
            dlon = (lon_deg - anchor_lon + 180.0) % 360.0 - 180.0
            dist_sq = dlat**2 + dlon**2

            r0, c0 = np.unravel_index(np.argmin(dist_sq), dist_sq.shape)
            matched_lat = float(lat_deg[r0, c0])
            matched_lon = float(lon_deg[r0, c0])

            # Validation check: matched coordinate must be within reasonable distance of anchor (< 2.0 degrees)
            coord_error_deg = math.sqrt((matched_lat - anchor_lat)**2 + ((matched_lon - anchor_lon + 180.0) % 360.0 - 180.0)**2)
            if coord_error_deg > 2.0:
                raise ValueError(
                    f"Anchor ({anchor_lat}, {anchor_lon}) is outside the satellite coverage disk. "
                    f"Nearest valid pixel ({matched_lat:.2f}, {matched_lon:.2f}) has coordinate error of {coord_error_deg:.2f}°."
                )

            # 4. Multi-Resolution Geographic Window Boundaries (honoring request.crop_size_km)
            # Native INSAT-3DS Imager spacing: 4 km/px (TIR1/WV) and 1 km/px (VIS).
            # At default ~500 km (496-528 km), preserve exact native 128x128 4km pixel window.
            crop_km = float(request.crop_size_km or 500.0)
            H4, W4 = lat_grid_raw.shape
            if abs(crop_km - 500.0) <= 16.0:
                half_win_4k = 64
            else:
                half_win_4k = max(8, int(round((crop_km / 2.0) / 4.0)))
            r_min_4k = max(0, r0 - half_win_4k)
            r_max_4k = min(H4, r0 + half_win_4k)
            c_min_4k = max(0, c0 - half_win_4k)
            c_max_4k = min(W4, c0 + half_win_4k)
            target_4k_side = half_win_4k * 2

            # In 1km space (VIS), window side scales 4x relative to 4km grid
            H1, W1 = H4 * 4, W4 * 4
            half_win_1k = half_win_4k * 4
            r_min_1k = max(0, 4 * r0 - half_win_1k)
            r_max_1k = min(H1, 4 * r0 + half_win_1k)
            c_min_1k = max(0, 4 * c0 - half_win_1k)
            c_max_1k = min(W1, 4 * c0 + half_win_1k)
            target_1k_side = half_win_1k * 2

            def _resample_to_128(arr_2d: np.ndarray) -> np.ndarray:
                if arr_2d.shape == (128, 128):
                    return arr_2d.astype(np.float32)
                t = torch.from_numpy(arr_2d.astype(np.float32)).unsqueeze(0).unsqueeze(0)
                mode = "area" if (arr_2d.shape[0] >= 128 and arr_2d.shape[1] >= 128) else "bilinear"
                kwargs = {"align_corners": False} if mode == "bilinear" else {}
                return F.interpolate(t, size=(128, 128), mode=mode, **kwargs).squeeze().numpy().astype(np.float32)

            # 5. Extract and Calibrate IR Channel (/IMG_TIR1)
            if "IMG_TIR1" not in h5f:
                raise KeyError("Dataset /IMG_TIR1 missing from HDF5 file.")
            
            raw_tir1_crop = h5f["IMG_TIR1"][0, r_min_4k:r_max_4k, c_min_4k:c_max_4k]
            if raw_tir1_crop.shape != (target_4k_side, target_4k_side):
                pad_tir1 = np.zeros((target_4k_side, target_4k_side), dtype=raw_tir1_crop.dtype)
                pad_tir1[:raw_tir1_crop.shape[0], :raw_tir1_crop.shape[1]] = raw_tir1_crop
                raw_tir1_crop = pad_tir1
                warnings.append(f"IR channel cropped window was boundary-padded to {target_4k_side}x{target_4k_side}.")

            tir1_lut = h5f["IMG_TIR1_TEMP"][:] if "IMG_TIR1_TEMP" in h5f else None
            tir1_dn = np.clip(raw_tir1_crop, 0, 1023)
            if tir1_lut is not None:
                tir1_tb = tir1_lut[tir1_dn]
                # Filter invalid/fill temperatures (999.0 or outside 150K-350K)
                valid_tir1 = (tir1_tb >= 150.0) & (tir1_tb <= 350.0)
                mean_tb = float(np.nanmean(tir1_tb[valid_tir1])) if np.any(valid_tir1) else 280.0
                tir1_tb_clean = np.where(valid_tir1, tir1_tb, mean_tb)
                ir_norm = _resample_to_128(
                    np.clip((tir1_tb_clean - self.IR_MIN_TEMP_K) / (self.IR_MAX_TEMP_K - self.IR_MIN_TEMP_K), 0.0, 1.0).astype(np.float32)
                )
            else:
                ir_norm = _resample_to_128(np.clip(tir1_dn / 1023.0, 0.0, 1.0).astype(np.float32))

            # 6. Extract and Calibrate Water Vapor Channel (/IMG_WV)
            if "IMG_WV" not in h5f:
                raise KeyError("Dataset /IMG_WV missing from HDF5 file.")

            raw_wv_crop = h5f["IMG_WV"][0, r_min_4k:r_max_4k, c_min_4k:c_max_4k]
            if raw_wv_crop.shape != (target_4k_side, target_4k_side):
                pad_wv = np.zeros((target_4k_side, target_4k_side), dtype=raw_wv_crop.dtype)
                pad_wv[:raw_wv_crop.shape[0], :raw_wv_crop.shape[1]] = raw_wv_crop
                raw_wv_crop = pad_wv
                warnings.append(f"WV channel cropped window was boundary-padded to {target_4k_side}x{target_4k_side}.")

            wv_lut = h5f["IMG_WV_TEMP"][:] if "IMG_WV_TEMP" in h5f else None
            wv_dn = np.clip(raw_wv_crop, 0, 1023)
            if wv_lut is not None:
                wv_tb = wv_lut[wv_dn]
                valid_wv = (wv_tb >= 150.0) & (wv_tb <= 350.0)
                mean_wv_tb = float(np.nanmean(wv_tb[valid_wv])) if np.any(valid_wv) else 240.0
                wv_tb_clean = np.where(valid_wv, wv_tb, mean_wv_tb)
                wv_norm = _resample_to_128(
                    np.clip((wv_tb_clean - self.WV_MIN_TEMP_K) / (self.WV_MAX_TEMP_K - self.WV_MIN_TEMP_K), 0.0, 1.0).astype(np.float32)
                )
            else:
                wv_norm = _resample_to_128(np.clip(wv_dn / 1023.0, 0.0, 1.0).astype(np.float32))

            # 7. Extract, Calibrate, and Resample Visible Channel (/IMG_VIS)
            if "IMG_VIS" not in h5f:
                raise KeyError("Dataset /IMG_VIS missing from HDF5 file.")

            raw_vis_crop = h5f["IMG_VIS"][0, r_min_1k:r_max_1k, c_min_1k:c_max_1k]
            if raw_vis_crop.shape != (target_1k_side, target_1k_side):
                pad_vis = np.zeros((target_1k_side, target_1k_side), dtype=raw_vis_crop.dtype)
                pad_vis[:raw_vis_crop.shape[0], :raw_vis_crop.shape[1]] = raw_vis_crop
                raw_vis_crop = pad_vis
                warnings.append(f"VIS channel cropped window was boundary-padded to {target_1k_side}x{target_1k_side}.")

            vis_lut = h5f["IMG_VIS_ALBEDO"][:] if "IMG_VIS_ALBEDO" in h5f else None
            vis_dn = np.clip(raw_vis_crop, 0, 1023)
            if vis_lut is not None:
                vis_albedo = vis_lut[vis_dn]
                vis_albedo_clean = np.nan_to_num(vis_albedo, nan=0.0, posinf=100.0, neginf=0.0)
                vis_tensor = torch.from_numpy(vis_albedo_clean).unsqueeze(0).unsqueeze(0).float()
                vis_resampled = F.interpolate(vis_tensor, size=(128, 128), mode="area").squeeze().numpy()
                vis_norm = np.clip((vis_resampled - self.VIS_MIN_ALBEDO_PCT) / (self.VIS_MAX_ALBEDO_PCT - self.VIS_MIN_ALBEDO_PCT), 0.0, 1.0).astype(np.float32)
            else:
                vis_tensor = torch.from_numpy(vis_dn.astype(np.float32)).unsqueeze(0).unsqueeze(0)
                vis_resampled = F.interpolate(vis_tensor, size=(128, 128), mode="area").squeeze().numpy()
                vis_norm = np.clip(vis_resampled / 1023.0, 0.0, 1.0).astype(np.float32)

            # 8. PMW Channel Zero-Filling
            pmw_norm = np.zeros((128, 128), dtype=np.float32)
            pmw_status = "ZERO_FILLED"
            warnings.append(
                "PMW channel unavailable in INSAT-3DS geostationary product; "
                "channel zero-filled to satisfy model tensor contract."
            )

        # 9. Assemble and Validate 4-Channel PyTorch Tensor
        stacked_numpy = np.stack([ir_norm, wv_norm, vis_norm, pmw_norm], axis=0)  # (4, 128, 128)
        
        # Sanitize any unexpected NaN/Inf
        clean_stacked = np.nan_to_num(stacked_numpy, nan=0.0, posinf=1.0, neginf=0.0)
        bounded_stacked = np.clip(clean_stacked, 0.0, 1.0)
        
        tensor_4ch = torch.from_numpy(bounded_stacked).unsqueeze(0).float()  # (1, 4, 128, 128)
        assert tensor_4ch.shape == (1, 4, 128, 128), f"Unexpected tensor shape: {tensor_4ch.shape}"
        assert torch.isfinite(tensor_4ch).all(), "Tensor contains non-finite values (NaN/Inf)"

        # 10. Spatial Bounds & Provenance Metadata
        lat_slice = lat_deg[r_min_4k:r_max_4k, c_min_4k:c_max_4k]
        lon_slice = lon_deg[r_min_4k:r_max_4k, c_min_4k:c_max_4k]
        valid_crop = (lat_slice < 1e5) & (lon_slice < 1e5)

        if np.any(valid_crop):
            min_lat_crop = float(np.min(lat_slice[valid_crop]))
            max_lat_crop = float(np.max(lat_slice[valid_crop]))
            min_lon_crop = float(np.min(lon_slice[valid_crop]))
            max_lon_crop = float(np.max(lon_slice[valid_crop]))
        else:
            min_lat_crop = anchor_lat - 2.25
            max_lat_crop = anchor_lat + 2.25
            min_lon_crop = anchor_lon - 2.25
            max_lon_crop = anchor_lon + 2.25

        spatial_bounds = {
            "min_latitude": round(min_lat_crop, 4),
            "max_latitude": round(max_lat_crop, 4),
            "min_longitude": round(min_lon_crop, 4),
            "max_longitude": round(max_lon_crop, 4),
        }

        navigation_meta = {
            "anchor_latitude": anchor_lat,
            "anchor_longitude": anchor_lon,
            "grid_row_index_4k": int(r0),
            "grid_col_index_4k": int(c0),
            "matched_latitude": round(matched_lat, 4),
            "matched_longitude": round(matched_lon, 4),
            "coordinate_error_deg": round(coord_error_deg, 4),
            "crop_window_4k": [int(r_min_4k), int(r_max_4k), int(c_min_4k), int(c_max_4k)],
            "crop_window_1k": [int(r_min_1k), int(r_max_1k), int(c_min_1k), int(c_max_1k)],
        }

        channel_stats = {
            "IR": {
                "min": float(ir_norm.min()),
                "max": float(ir_norm.max()),
                "mean": float(ir_norm.mean()),
                "raw_tb_min_k": float(np.min(tir1_tb_clean)) if tir1_lut is not None else None,
                "raw_tb_max_k": float(np.max(tir1_tb_clean)) if tir1_lut is not None else None,
            },
            "WV": {
                "min": float(wv_norm.min()),
                "max": float(wv_norm.max()),
                "mean": float(wv_norm.mean()),
                "raw_tb_min_k": float(np.min(wv_tb_clean)) if wv_lut is not None else None,
                "raw_tb_max_k": float(np.max(wv_tb_clean)) if wv_lut is not None else None,
            },
            "VIS": {
                "min": float(vis_norm.min()),
                "max": float(vis_norm.max()),
                "mean": float(vis_norm.mean()),
            },
            "PMW": {
                "min": 0.0,
                "max": 0.0,
                "mean": 0.0,
                "status": "ZERO_FILLED",
            },
            "tensor_min": float(tensor_4ch.min()),
            "tensor_max": float(tensor_4ch.max()),
            "tensor_mean": float(tensor_4ch.mean()),
            "processing_time_ms": round((time.perf_counter() - start_time) * 1000.0, 2),
        }

        timestamp_str = acq_start if acq_start else datetime.now(timezone.utc).isoformat()

        raster_meta = SatelliteRasterMetadata(
            source=f"{sat_name}_{sensor_name}",
            channel_order=self.CHANNEL_ORDER,
            source_resolutions={
                "IR": "4km (IMG_TIR1)",
                "WV": "4km (IMG_WV)",
                "VIS": "1km (IMG_VIS)",
                "PMW": "UNAVAILABLE (ZERO_FILLED)",
            },
            target_resolution=f"{self.TARGET_WIDTH}x{self.TARGET_HEIGHT}",
            resampling_method="area_resampling_vis",
            pmw_status=pmw_status,
            spatial_bounds=spatial_bounds,
            anchor_latitude=anchor_lat,
            anchor_longitude=anchor_lon,
            crop_size_km=request.crop_size_km,
            timestamp=timestamp_str,
            provenance="REAL_MOSDAC_INSAT3DS",
            is_demo_fixture=False,
        )

        output_contract = SatelliteAdapterOutput(
            channels=self.CHANNEL_ORDER,
            anchor_latitude=anchor_lat,
            anchor_longitude=anchor_lon,
            timestamp=timestamp_str,
            crop_size_km=request.crop_size_km,
            pmw_status=pmw_status,
            source=f"{sat_name}_{sensor_name}",
            provenance="REAL_MOSDAC_INSAT3DS",
            metadata=raster_meta,
            warnings=warnings,
        )

        return RealMOSDACParseResult(
            channels=self.CHANNEL_ORDER,
            tensor=tensor_4ch,
            output_contract=output_contract,
            stats=channel_stats,
            navigation=navigation_meta,
            source_file_sha256=file_sha256,
            provenance="REAL_MOSDAC_INSAT3DS",
            warnings=warnings,
        )


real_mosdac_parser = RealMOSDACParser()
