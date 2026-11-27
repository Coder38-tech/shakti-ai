# PHASE 4.10D — LIVE SATELLITE INGESTION STATUS & PROVENANCE DASHBOARD

## Overview
Phase 4.10D delivers comprehensive operational visibility, strict telemetry integration, and complete data provenance across the SHAKTI AI / Cyclone Intelligence Platform frontend and backend health endpoints.

## Critical Truthfulness Rules
1. **No Fake Live Feeds**: The system strictly refrains from claiming `LIVE MOSDAC` or `LIVE SATELLITE` feeds unless an authenticated automated network acquisition has occurred and been verified by the backend.
2. **Distinct Operational States**:
   - `NOT_CONFIGURED`: Background polling is disabled or MOSDAC government credentials are not configured in the environment.
   - `OFFLINE_VERIFIED`: Real MOSDAC INSAT-3DS L1B HDF5 product (`3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5`) is cryptographically verified via SHA-256 and available for multi-spectral analysis and ML inference.
   - `AUTOMATED_MOSDAC`: Displayed ONLY when an authenticated background polling cycle has acquired and processed a live product.
   - `INGESTION_FAILED`: Rendered if a polling cycle encounters an error, with sanitized error messaging while preserving previously processed product metadata.
3. **PMW Channel Truthfulness**: Passive Microwave channel (slot 3) is explicitly labeled as `ZERO_FILLED` to satisfy the 4-channel tensor contract `(1, 4, 128, 128)` and is never presented as observed radiometry.

## Backend Status & Telemetry Contract
Endpoint: `GET /api/v1/health/` and `GET /api/v1/health/ingestion`
```json
{
  "ingestion_enabled": false,
  "service_running": false,
  "status": "idle",
  "operational_status": "OFFLINE_VERIFIED",
  "dataset_id": "3SIMG_L1B_STD",
  "poll_interval_seconds": 1800,
  "last_poll_time": null,
  "last_successful_acquisition": null,
  "last_processed_product": "3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5",
  "last_observation_timestamp": "2026-09-25T23:30:27.693Z",
  "products_processed_count": 0,
  "last_error": null,
  "offline_sample_available": true,
  "offline_sample_filename": "3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5",
  "offline_sample_sha256": "28870c244a987b4b98ab6affe10e5bdd34ad422471bd2c2aba8c1544954e4e08"
}
```

## Security & Sanitization
- Passwords, access tokens, and authorization headers are strictly excluded from all health and telemetry payloads.
- Backend error messages are sanitized before client serialization.

## Provenance Mapping
- Satellite: `REAL_MOSDAC_INSAT3DS`
- Baseline Observation: `DATABASE_OBSERVED`
- Center Position Fix: `MODEL_PREDICTED_ANCHORED`
- Intensity Estimation: `MODEL_PREDICTED`
- Rapid Intensification: `MODEL_PREDICTED`
- Track Prediction: `MODEL_PREDICTED`
- PMW Channel: `ZERO_FILLED`

## Network Status Statement
Real automated MOSDAC network acquisition has not been verified in this environment unless a successful authenticated acquisition was actually performed during this phase.
