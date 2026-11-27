# Phase 4.10D-UI/UPLOAD: Satellite Product Upload Implementation

## Executive Summary
This document details the implementation of Phase 4.10D-UI/UPLOAD for the SHAKTI AI / Cyclone Intelligence Platform. The product upload capability allows meteorological analysts to manually upload standard INSAT-3DS L1B HDF5 (`.h5`, `.hdf5`) products directly through the Satellite Analysis workstation and seamlessly execute the unified multi-modal ML forecasting pipeline.

---

## Architecture & Integration

```
User HDF5 Upload (.h5)
       ↓
POST /api/v1/ml/satellite/upload (FastAPI)
       ↓
HDF5 Validation & Dataset Inspection
       ├── /IMG_TIR1 (Thermal IR)
       ├── /IMG_WV (Water Vapor)
       ├── /IMG_VIS (Visible)
       ├── /Latitude & /Longitude (Navigation Grids)
       └── Calibrations (/IMG_TIR1_TEMP, etc.)
       ↓
Metadata Extraction & SHA-256 Checksum
       ↓
Saved to data/raw/satellite_uploads/
       ↓
Truthful Validation Metadata Returned to Frontend
       ↓
Frontend Trigger: POST /api/v1/ml/forecast
       ├── satellite_source: "UPLOADED_MOSDAC_INSAT3DS"
       └── satellite_file_path: "satellite_uploads/..."
       ↓
Unified ML Orchestrator (CycloneIntelligenceOrchestrator)
       ├── 500 km Geographic Crop around Database Anchor
       ├── Calibrated 4-Channel Tensor (1, 4, 128, 128)
       ├── PMW ZERO_FILLED contract enforcement
       └── Multi-Modal Model Inference:
           ├── AnchoredCenterDetector (MODEL_PREDICTED_ANCHORED)
           ├── Intensity Estimator (MODEL_PREDICTED)
           ├── Rapid Intensification Predictor (MODEL_PREDICTED)
           └── Track Predictor (MODEL_PREDICTED)
```

---

## Upload Endpoint Details

- **Path**: `POST /api/v1/ml/satellite/upload`
- **Payload**: `multipart/form-data` with `file: UploadFile`
- **Supported Formats**: INSAT-3DS L1B Standard HDF5 (`.h5`, `.hdf5`)
- **Size Limit**: 500 MB max file size
- **Storage Location**: `backend/data/raw/satellite_uploads/`

### Validation Steps
1. **Extension & Header Check**: Strict `.h5`/`.hdf5` extension validation.
2. **HDF5 Structure & Integrity**: Verified via `h5py.File`.
3. **Multi-Spectral Channels**: Verifies presence of `/IMG_TIR1`, `/IMG_WV`, `/IMG_VIS`.
4. **Navigation Grids**: Verifies presence and 2D grid matching of `/Latitude` and `/Longitude`.
5. **Calibrations**: Inspects `/IMG_TIR1_TEMP`, `/IMG_WV_TEMP`, `/IMG_VIS_ALBEDO`.
6. **Attributes & Timestamp**: Truthfully decodes `Satellite_Name`, `Sensor_Name`, `Acquisition_Start_Time`.
7. **SHA-256 Generation**: Streaming SHA-256 digest computation.

---

## Provenance Semantics

Uploaded satellite products strictly adhere to truthful provenance standards:
- `provenance["satellite"]`: `"UPLOADED_MOSDAC_INSAT3DS"` (never claimed as automated live feed)
- `provenance["pmw"]`: `"ZERO_FILLED"` (reflecting lack of PMW sensor on INSAT-3DS imager)
- `provenance["baseline_data"]`: `"DATABASE_OBSERVED"`
- `provenance["center"]`: `"MODEL_PREDICTED_ANCHORED"`
- `provenance["intensity"]`: `"MODEL_PREDICTED"`
- `provenance["rapid_intensification"]`: `"MODEL_PREDICTED"`
- `provenance["track_forecast"]`: `"MODEL_PREDICTED"`

---

## Security & Sanitization
1. **Path Traversal Protection**: Enforced via `_resolve_safe_satellite_path` restricting paths strictly to `backend/data/raw/`.
2. **Sanitized Error Handling**: Server paths, secrets, and internal stack traces are suppressed; descriptive user-facing HTTP 400/413/500 errors are returned.
3. **No Overwrites of Reference Data**: Uploads are partitioned under `satellite_uploads/` without modifying the verified sample `3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5`.

---

## Test Verification Summary
- **Total Backend Tests Passing**: 79/79 (72 existing + 7 new upload tests)
  - `tests/test_mosdac_ingestion.py`: 12 passed
  - `tests/test_mosdac_acquisition.py`: 11 passed
  - `tests/test_real_mosdac_parser.py`: 11 passed
  - `tests/test_satellite_adapter.py`: 18 passed
  - `tests/test_real_mosdac_orchestrator.py`: 7 passed
  - `tests/test_unified_orchestrator.py`: 13 passed
  - `tests/test_satellite_upload.py`: 7 passed
- **TypeScript Typecheck**: `npx tsc --noEmit` exited with 0 errors.
- **Model Checkpoints**: All 6 PyTorch model checkpoints verified intact.
- **Reference MOSDAC File**: SHA-256 `28870c244a987b4b98ab6affe10e5bdd34ad422471bd2c2aba8c1544954e4e08` verified unchanged.
