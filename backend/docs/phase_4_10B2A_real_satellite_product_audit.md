# Phase 4.10B-2A: Real Satellite Product Acquisition & Compatibility Audit Report
**Cyclone SHAKTI — Real Satellite Product Acquisition & Compatibility Audit**  
*Date: 2026-09-26*  
*Mode: STRICT INSPECTION / PLANNING ONLY*  
*Status: REAL SATELLITE DATA STATUS: REQUIRES SOURCE ACCESS*

---

## 1. Executive Summary

Phase 4.10B-2A conducted an exhaustive inspection and planning audit to establish the technical requirements, channel mappings, geospatial metadata standards, and acquisition procedures required to validate the offline satellite adapter (`OfflineSatelliteAdapter`) against **real satellite product files** (HDF5 / NetCDF / GeoTIFF).

The audit verified that the Phase 4.10B-1 adapter successfully produces the exact `(1, 4, 128, 128)` float32 tensor required by `AnchoredCenterDetector`. However, transitioning from deterministic test fixtures to real satellite products requires integrating low-level raster file readers (HDF5/NetCDF4 datasets) and handling native geostationary projection navigation grids.

---

## 2. Current Adapter Capabilities & File Ingestion State

Inspection of `backend/app/satellite/adapter.py`:

- **Input Interface**: `process_raw_channels(channels_dict, request, source_metadata, is_demo)`.
- **Supported In-Memory Formats**: 2D NumPy arrays (`np.ndarray`) and 2D PyTorch tensors (`torch.Tensor`).
- **Channel Mapping**: Explicit array mapping `0=IR`, `1=WV`, `2=VIS`, `3=PMW`.
- **Geospatial Processing**: Accepts verified database anchor `(anchor_latitude, anchor_longitude)`, computes bounding coordinates with cosine latitude scaling, and applies circular dateline wrapping (`[-180.0, 180.0]`).
- **Resampling**: Bilinear interpolation from arbitrary 2D source resolutions to `128 × 128`.
- **Normalization**: Clamps pixel values to `[0.0, 1.0]` float32 with full NaN/Inf sanitization.
- **Current Limitation**: The adapter currently expects pre-extracted 2D channel matrices; it does not yet include the direct HDF5 / NetCDF4 disk file parser.

---

## 3. Provider Stubs Audit

Inspection of `backend/app/satellite/provider.py` and `backend/app/data/provider.py`:

- `INSAT3DProvider`: Abstract class implementation returning stub URLs (`https://mosdac.gov.in/stub/insat3d/...`).
- `INSAT3DRProvider`: Abstract class implementation returning stub URLs (`https://mosdac.gov.in/stub/insat3dr/...`).
- `MOSDACProvider` / `IBTrACSProvider` / `IMDBestTrackProvider`: Stubs returning empty lists.
- **Conclusion**: Provider classes serve as architectural interfaces only; no live network access, credentials, or automated file fetchers are currently implemented.

---

## 4. Real Satellite Product Technical Requirements

### Required For First Real-Data Validation:
1. **Multi-Spectral Bands**:
   - **IR (Thermal Infrared)**: ~10.8 µm (e.g. INSAT-3D/3DR TIR-1, GOES ABI Band 13, or SEVIRI IR 10.8).
   - **WV (Water Vapor)**: ~6.8 µm (e.g. INSAT-3D/3DR WV, GOES ABI Band 8, or SEVIRI WV 6.2/7.3).
   - **VIS (Visible)**: ~0.65 µm (e.g. INSAT-3D/3DR VIS, GOES ABI Band 2, or SEVIRI VIS 0.6).
2. **Metadata Requirements**:
   - Navigation / Geolocation: Latitude/Longitude coordinate grids or geostationary projection parameters.
   - Temporal: Exact UTC observation timestamp.
   - Radiometric: Gain, offset, or digital number (DN) calibration tables.

### Optional / Future Validation:
- **PMW (Passive Microwave)**: Polar microwave granule (e.g. GPM GMI 37/89 GHz or AMSR2) co-registered with the optical observation.

---

## 5. Training vs. Real Satellite vs. Adapter Representation

| Feature | Training Benchmark (`Cyclone_Images.h5`) | Real Satellite Product (e.g. MOSDAC HDF5) | Offline Adapter Output | Compatibility Status |
| :--- | :--- | :--- | :--- | :--- |
| **Tensor Shape** | `(4, 128, 128)` | Full disk / sector (e.g. 2816×2816) | `(1, 4, 128, 128)` | **COMPATIBLE VIA RESAMPLING** |
| **Channel Order** | `[IR, WV, VIS, PMW]` | Discrete HDF5 datasets (`/TIR1`, `/WV`, `/VIS`) | `[IR, WV, VIS, PMW]` | **COMPATIBLE VIA CHANNEL MAP** |
| **Spatial Bounds** | Pre-cropped storm tile (no bounds) | Full georeferenced raster with projection metadata | 500 km bounding box centered on DB anchor | **COMPATIBLE VIA ANCHOR CROP** |
| **Normalization** | Scaled `[0.0, 1.0]` (from `/255`) | 10-bit / 16-bit Raw DN or Kelvin | Bounded `[0.0, 1.0]` float32 | **COMPATIBLE VIA NORMALIZER** |
| **PMW Channel** | Present in HDF5 dataset | **Not present on geostationary INSAT payload** | Zero-filled (`pmw_status="ZERO_FILLED"`) | **COMPATIBLE WITH LIMITATIONS** |

---

## 6. Passive Microwave (PMW) Dual-Case Strategy

### Case A — Dual Satellite Co-Registration (Optical + Polar Microwave)
- **Input**: INSAT-3D/3DR (IR, WV, VIS) + Polar Orbiter (GPM/AMSR2 PMW overpass).
- **Adapter Output**:
  - `tensor`: Full 4-channel active tensor.
  - `pmw_status`: `"OBSERVED"`.
  - `provenance`: `"MULTI_SENSOR_CORE_SATELLITE"`.

### Case B — Single-Source Geostationary (Standard Operational INSAT)
- **Input**: INSAT-3D/3DR (IR, WV, VIS) only.
- **Adapter Output**:
  - `tensor`: Channel 3 populated with zeros.
  - `pmw_status`: `"ZERO_FILLED"`.
  - `provenance`: `"GEOSTATIONARY_OPTICAL_PMW_MASKED"`.
  - `warnings`: `["Passive Microwave (PMW) channel not provided by sensor feed. Channel 3 zero-filled for tensor contract compatibility."]`.
- **Scientific Truthfulness**: Case B provides architectural tensor compatibility with the trained neural network, but does **not** claim real microwave cloud-penetration observations.

---

## 7. Real Data Acquisition Plan

To validate the adapter against real data in Phase 4.10B-2 without live credentials:

1. **Product Format Selection**: Standard HDF5 (`.h5` / `.hdf5`) or NetCDF4 (`.nc` / `.nc4`) granule.
2. **Access Method**:
   - Utilize legitimate public-access / open-archive meteorological sample granules (e.g. historical INSAT-3D/3DR sample product from ISRO open archive, or open-access NOAA storm granule).
   - Place sample file in `backend/data/raw/satellite_samples/` for offline testing.
3. **No Live Secrets**: No API keys, credentials, or live network calls will be embedded in code or configuration.

---

## 8. Success Criteria for Phase 4.10B-2 Implementation

A successful Phase 4.10B-2 implementation must prove:

1. **File Decoding**: Adapter successfully opens and parses real HDF5 / NetCDF / GeoTIFF files from disk.
2. **Channel Extraction**: IR, WV, and VIS 2D raster matrices are correctly extracted from file datasets.
3. **Geospatial Interpretation**: Product navigation grid or projection parameters are converted to geographic coordinates.
4. **Anchor-Based Cropping**: Verified database cyclone anchor coordinates `(lat, lon)` are used to extract the 500 km spatial window.
5. **Exact Tensor Output**: Produces a `(1, 4, 128, 128)` float32 PyTorch tensor.
6. **Finite Sanitization**: All pixel values are finite numbers strictly within `[0.0, 1.0]`.
7. **Correct Channel Ordering**: Channels adhere to `[0: IR, 1: WV, 2: VIS, 3: PMW]`.
8. **Truthful PMW Status**: `pmw_status` accurately reflects `"OBSERVED"` or `"ZERO_FILLED"`.
9. **Model Inference**: Tensor is directly accepted by `AnchoredCenterDetector` and produces valid predicted displacement coordinates.
10. **Checkpoint Immutability**: All 6 neural network `.pt` checkpoints remain 100% byte-for-byte identical.

---

## 9. Files Inspected

- `backend/app/satellite/adapter.py`
- `backend/app/satellite/provider.py`
- `backend/app/data/provider.py`
- `backend/scripts/center_dataset.py`
- `backend/scripts/verify_center_dataset.py`
- `backend/data/processed/center_detection/split_manifest.json`
- `backend/app/ml/center_detection.py`
- `backend/app/ml/service.py`
- `backend/tests/test_satellite_adapter.py`

---

## 10. Final Status

# **REAL SATELLITE DATA STATUS: REQUIRES SOURCE ACCESS**
