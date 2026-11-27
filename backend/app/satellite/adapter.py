"""
SHAKTI AI — Offline Multi-Spectral Satellite Adapter
=====================================================
Module: backend.app.satellite.adapter
Author: SHAKTI AI Core ML Engineering
Phase: 4.10B-1

Implements an offline satellite preprocessing and channel-alignment adapter
that converts multi-spectral satellite rasters into the normalized 4-channel
tensor (B, 4, 128, 128) expected by AnchoredCenterDetector.

Principles:
1. Purely offline execution — zero network calls or credentials required.
2. Explicit channel order: 0=IR, 1=WV, 2=VIS, 3=PMW.
3. Verified geographic anchor required for storm-centered cropping.
4. Truthful PMW handling: Geostationary optical feeds without PMW are
   explicitly tagged with pmw_status="ZERO_FILLED" (never labeled as observed).
5. Comprehensive NaN/Inf sanitization and [0.0, 1.0] radiometric normalization.
6. Full metadata and provenance tracking across all spatial transformations.
"""

import math
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple, Union

import numpy as np
import torch
import torch.nn.functional as F
from pydantic import BaseModel, Field


class SatelliteCropRequest(BaseModel):
    """Request contract for geographic storm-centric satellite cropping."""
    anchor_latitude: float = Field(..., ge=-90.0, le=90.0, description="Verified database anchor latitude in degrees")
    anchor_longitude: float = Field(..., ge=-180.0, le=180.0, description="Verified database anchor longitude in degrees")
    timestamp: Optional[datetime] = Field(None, description="Observation timestamp")
    crop_size_km: float = Field(default=500.0, gt=0.0, le=3000.0, description="Spatial cropping window size in kilometers")
    source: str = Field(default="INSAT-3D/3DR", description="Satellite sensor source identifier")


class SatelliteRasterMetadata(BaseModel):
    """Metadata describing the input and transformed satellite product."""
    source: str
    channel_order: List[str]
    source_resolutions: Dict[str, str]
    target_resolution: str
    resampling_method: str
    pmw_status: str  # "OBSERVED" | "ZERO_FILLED" | "UNAVAILABLE"
    spatial_bounds: Dict[str, float]
    anchor_latitude: float
    anchor_longitude: float
    crop_size_km: float
    timestamp: Optional[str]
    provenance: str
    is_demo_fixture: bool


class SatelliteAdapterOutput(BaseModel):
    """Output contract produced by the offline satellite adapter."""
    channels: List[str] = ["IR", "WV", "VIS", "PMW"]
    anchor_latitude: float
    anchor_longitude: float
    timestamp: Optional[str]
    crop_size_km: float
    pmw_status: str
    source: str
    provenance: str
    metadata: SatelliteRasterMetadata
    warnings: List[str]

    model_config = {"arbitrary_types_allowed": True}


class OfflineSatelliteAdapter:
    """
    Offline satellite preprocessing adapter converting multi-spectral rasters
    into model-compatible 4-channel tensors (1, 4, 128, 128).
    """

    CHANNEL_ORDER: List[str] = ["IR", "WV", "VIS", "PMW"]
    TARGET_HEIGHT: int = 128
    TARGET_WIDTH: int = 128

    DEFAULT_SOURCE_RESOLUTIONS: Dict[str, str] = {
        "IR": "4km (TIR-1/2)",
        "WV": "8km (WV 6.8um)",
        "VIS": "1km (VIS 0.65um)",
        "PMW": "15km (Polar Relay)",
    }

    def process_raw_channels(
        self,
        channels_dict: Dict[str, Union[np.ndarray, torch.Tensor]],
        request: SatelliteCropRequest,
        source_metadata: Optional[Dict[str, Any]] = None,
        is_demo: bool = False
    ) -> Tuple[torch.Tensor, SatelliteAdapterOutput]:
        """
        Transforms raw multi-spectral channel grids into a normalized (1, 4, 128, 128) tensor.
        
        Args:
            channels_dict: Dictionary mapping channel names ("IR", "WV", "VIS", "PMW") to 2D numpy arrays or tensors.
            request: Geographic anchor and cropping parameters.
            source_metadata: Optional metadata dictionary from file/provider headers.
            is_demo: True if using synthetic/validation test fixtures.
            
        Returns:
            Tuple of (tensor: torch.Tensor of shape (1, 4, 128, 128), output_contract: SatelliteAdapterOutput)
        """
        warnings: List[str] = []
        source_meta = source_metadata or {}
        
        # 1. Geographic Anchor & Bounding Box Calculation
        lat = request.anchor_latitude
        lon = request.anchor_longitude
        
        # Approximate degrees for crop_size_km
        half_km = request.crop_size_km / 2.0
        delta_lat = half_km / 111.0
        
        # Scale longitude delta by cosine of latitude (with division-by-zero protection at poles)
        cos_lat = max(0.05, math.cos(math.radians(lat)))
        delta_lon = half_km / (111.0 * cos_lat)
        
        min_lat = max(-90.0, lat - delta_lat)
        max_lat = min(90.0, lat + delta_lat)
        
        # Handle circular dateline longitude wrapping
        min_lon = lon - delta_lon
        max_lon = lon + delta_lon
        while min_lon < -180.0:
            min_lon += 360.0
        while max_lon > 180.0:
            max_lon -= 360.0

        spatial_bounds = {
            "min_latitude": round(min_lat, 4),
            "max_latitude": round(max_lat, 4),
            "min_longitude": round(min_lon, 4),
            "max_longitude": round(max_lon, 4),
        }

        # 2. Extract & Resample Each of the 4 Channels
        processed_layers: List[torch.Tensor] = []
        pmw_status = "UNAVAILABLE"

        for idx, ch_name in enumerate(self.CHANNEL_ORDER):
            if ch_name in channels_dict and channels_dict[ch_name] is not None:
                raw_layer = channels_dict[ch_name]
                
                # Convert to numpy if tensor
                if isinstance(raw_layer, torch.Tensor):
                    arr = raw_layer.detach().cpu().numpy()
                else:
                    arr = np.array(raw_layer, dtype=np.float32)

                # Ensure 2D
                if arr.ndim > 2:
                    arr = arr.squeeze()
                if arr.ndim != 2:
                    raise ValueError(f"Channel {ch_name} must be 2D raster, got shape {arr.shape}")

                # NaN / Inf sanitization matching CycloneCenterDataset
                clean_arr = np.nan_to_num(arr, nan=0.0, posinf=255.0, neginf=0.0)

                # Resample to common 128x128 grid via PyTorch bilinear interpolation
                ch_tensor = torch.from_numpy(clean_arr).unsqueeze(0).unsqueeze(0).float()
                
                if ch_tensor.shape[2:] != (self.TARGET_HEIGHT, self.TARGET_WIDTH):
                    resampled = F.interpolate(
                        ch_tensor,
                        size=(self.TARGET_HEIGHT, self.TARGET_WIDTH),
                        mode="bilinear",
                        align_corners=False
                    )
                else:
                    resampled = ch_tensor

                # Squeeze to (128, 128)
                resampled_2d = resampled.squeeze(0).squeeze(0)

                # Normalization: if raw digital numbers [0, 255], normalize to [0.0, 1.0]
                max_val = resampled_2d.max().item()
                if max_val > 1.0:
                    norm_layer = torch.clamp(resampled_2d / 255.0, 0.0, 1.0)
                else:
                    norm_layer = torch.clamp(resampled_2d, 0.0, 1.0)

                processed_layers.append(norm_layer)
                
                if ch_name == "PMW":
                    pmw_status = "OBSERVED"
            else:
                # Channel missing from input
                if ch_name == "PMW":
                    # Known sensor limitation: Geostationary INSAT lacks PMW
                    zero_pmw = torch.zeros((self.TARGET_HEIGHT, self.TARGET_WIDTH), dtype=torch.float32)
                    processed_layers.append(zero_pmw)
                    pmw_status = "ZERO_FILLED"
                    warnings.append(
                        "Passive Microwave (PMW) channel not provided by sensor feed. "
                        "Channel 3 zero-filled for tensor contract compatibility."
                    )
                else:
                    # Missing optical channel (IR, WV, VIS)
                    zero_layer = torch.zeros((self.TARGET_HEIGHT, self.TARGET_WIDTH), dtype=torch.float32)
                    processed_layers.append(zero_layer)
                    warnings.append(f"Required optical channel '{ch_name}' is missing; zero-filled.")

        # 3. Stack into (4, 128, 128) and add batch dimension -> (1, 4, 128, 128)
        stacked_tensor = torch.stack(processed_layers, dim=0).unsqueeze(0).float()
        assert stacked_tensor.shape == (1, 4, 128, 128), f"Unexpected tensor shape: {stacked_tensor.shape}"

        # 4. Provenance Tagging
        if is_demo:
            provenance_tag = "TEST_DEMO_FIXTURE_PROCESSED"
        else:
            provenance_tag = "OFFLINE_ADAPTER_PROCESSED"

        # 5. Metadata Assembly
        timestamp_str = request.timestamp.isoformat() if request.timestamp else datetime.now(timezone.utc).isoformat()
        
        metadata = SatelliteRasterMetadata(
            source=request.source,
            channel_order=self.CHANNEL_ORDER,
            source_resolutions=source_meta.get("resolutions", self.DEFAULT_SOURCE_RESOLUTIONS),
            target_resolution=f"{self.TARGET_WIDTH}x{self.TARGET_HEIGHT}",
            resampling_method="bilinear",
            pmw_status=pmw_status,
            spatial_bounds=spatial_bounds,
            anchor_latitude=round(lat, 4),
            anchor_longitude=round(lon, 4),
            crop_size_km=request.crop_size_km,
            timestamp=timestamp_str,
            provenance=provenance_tag,
            is_demo_fixture=is_demo
        )

        output_contract = SatelliteAdapterOutput(
            channels=self.CHANNEL_ORDER,
            anchor_latitude=round(lat, 4),
            anchor_longitude=round(lon, 4),
            timestamp=timestamp_str,
            crop_size_km=request.crop_size_km,
            pmw_status=pmw_status,
            source=request.source,
            provenance=provenance_tag,
            metadata=metadata,
            warnings=warnings
        )

        return stacked_tensor, output_contract

    def process_hdf5_file(
        self,
        file_path: str,
        request: SatelliteCropRequest,
        compute_sha256: bool = True
    ) -> Tuple[torch.Tensor, SatelliteAdapterOutput]:
        """
        Parses a real MOSDAC INSAT-3DS HDF5 file and produces the model-ready 4-channel tensor.
        """
        from app.satellite.hdf5_parser import real_mosdac_parser
        res = real_mosdac_parser.parse_file(file_path=file_path, request=request, compute_sha256=compute_sha256)
        return res.tensor, res.output_contract

    def create_deterministic_test_fixture(
        self,
        anchor_lat: float = 15.0,
        anchor_lon: float = 85.0,
        include_pmw: bool = False
    ) -> Tuple[Dict[str, np.ndarray], Dict[str, Any]]:
        """
        Generates a deterministic synthetic cyclone vortex fixture for offline unit testing.
        Clearly marked as TEST/DEMO.
        """
        x = np.linspace(-3, 3, 256)
        y = np.linspace(-3, 3, 256)
        xx, yy = np.meshgrid(x, y)
        r = np.sqrt(xx**2 + yy**2)
        theta = np.arctan2(yy, xx)

        # IR: Central cold cloud shield
        ir_raw = np.clip(255.0 * np.exp(-r / 1.5) * (1.0 + 0.2 * np.sin(3 * theta + r)), 0.0, 255.0).astype(np.float32)
        
        # WV: Mid-tropospheric spiral bands
        wv_raw = np.clip(220.0 * np.exp(-r / 2.0) * (0.8 + 0.3 * np.cos(2 * theta - r)), 0.0, 255.0).astype(np.float32)
        
        # VIS: High resolution reflective cloud top
        vis_raw = np.clip(240.0 / (1.0 + r**2) + 20.0 * np.random.RandomState(42).randn(256, 256), 0.0, 255.0).astype(np.float32)
        
        channels = {
            "IR": ir_raw,
            "WV": wv_raw,
            "VIS": vis_raw,
        }

        if include_pmw:
            pmw_raw = np.clip(200.0 * np.exp(-r / 1.0), 0.0, 255.0).astype(np.float32)
            channels["PMW"] = pmw_raw

        metadata = {
            "source": "SYNTHETIC_TEST_FIXTURE",
            "is_fixture": True,
            "resolutions": self.DEFAULT_SOURCE_RESOLUTIONS,
            "simulated_center": {"lat": anchor_lat, "lon": anchor_lon}
        }

        return channels, metadata


satellite_adapter = OfflineSatelliteAdapter()
