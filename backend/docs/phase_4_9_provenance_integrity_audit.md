# Phase 4.9: End-to-End Data Provenance & Model Output Integrity Audit Report
**Cyclone SHAKTI — Unified Intelligence Pipeline Provenance Audit**  
*Date: 2026-09-26*  
*Mode: STRICT INSPECTION ONLY*  
*Verdict: PROVENANCE STATUS: PASS*

---

## 1. Executive Summary
Phase 4.9 conducted an end-to-end data provenance, pipeline integrity, and calibration audit across the Cyclone SHAKTI platform. The audit verified that database observations, ML model inputs/outputs, unified orchestration schemas, API response contracts, and frontend rendering pipelines maintain strict separation between ground-truth observations (`DATABASE_OBSERVED`), model predictions (`MODEL_PREDICTED`, `MODEL_PREDICTED_ANCHORED`), honest fallback states (`FALLBACK_NO_ANCHOR`, `INSUFFICIENT_OBSERVATIONS`), and uncalibrated model confidence (`0.0`).

Zero integrity violations, zero synthetic data pollutions, and zero ground-truth overwrites were detected.

---

## 2. Complete Data Flow Trace

```
DATABASE / SATELLITE
  ├── PostgreSQL/SQLite: cyclone_observations table (Raw observed fixes)
  └── Multi-Spectral Imagery: 4-channel tensor (128x128) / Provider stub
         ↓
OBSERVATION FILTERING & PARTITIONING (orchestrator_service.py)
  ├── Filter: Valid geographic constraints (-90 <= lat <= 90, -180 <= lon <= 180)
  ├── Sort: Chronological UTC timestamp ordering
  ├── Partition: prior_observations (< curr_time) vs up_to_current_observations (<= curr_time)
  └── Baseline: Latest verified observation at/before curr_time (DATABASE_OBSERVED)
         ↓
MODEL PREPROCESSING & INPUT TENSORS
  ├── AnchoredCenterDetector: img_tensor (1, 4, 128, 128) + [prev_lat, prev_lon, dt_hours]
  ├── IntensityEstimator: [lat/30, (lon-40)/60, (year-1990)/33, month/12]
  ├── RIPredictor: [lat/30, (lon-40)/60, wind_knots/150, month/12]
  └── TrackPredictor: Exactly 8 sequential historical fixes [lat/30, (lon-40)/60, wind/150, (pres-900)/150]
         ↓
INDEPENDENT PYTORCH MODELS (backend/app/ml/*)
  ├── AnchoredCenterDetector: ResNet-18 Backbone -> Relative displacement (dLat, dLon)
  ├── IntensityEstimator: MLP -> Maximum wind speed in knots -> km/h conversion
  ├── RIPredictor: MLP -> Sigmoid probability [0.0, 1.0] -> Binary classification
  └── TrackPredictor: Autoregressive LSTM -> 16 future steps (+3h to +48h)
         ↓
PREDICTIONS & PROVENANCE TAGGING
  ├── Center: MODEL_PREDICTED_ANCHORED (or FALLBACK_NO_ANCHOR if no prior fix)
  ├── Intensity: MODEL_PREDICTED
  ├── Rapid Intensification: MODEL_PREDICTED
  └── Track: MODEL_PREDICTED (or INSUFFICIENT_OBSERVATIONS if obs < 8)
         ↓
ORCHESTRATOR UNIFICATION (POST /api/v1/ml/forecast)
  └── Assembles UnifiedForecastResponse with per-component provenance, latency, & warnings
         ↓
FRONTEND CONSUMPTION (lib/api/client.ts -> getUnifiedForecast)
         ↓
FRONTEND RENDERING
  ├── Dashboard: Active storm intensity + RI advisory + uncalibrated badge
  ├── Cyclone Intelligence: Anchored displacement card + model breakdown + provenance badges
  ├── Track Forecast: 16 future trajectory points (+3h to +48h) + expanding uncertainty cones
  ├── Alerts & Risk: Risk categorization + landfall distance + RI probability
  └── Satellite Analysis: Truthfully marked "Awaiting Government API Handshake"
```

---

## 3. Database Observations Layer

1. **Storage Location**: Table `cyclone_observations` (`backend/app/models/cyclone.py`).
2. **Schema Fields**:
   - `id`: Primary key (UUID string)
   - `cyclone_id`: Foreign key referencing `cyclones.id` (ON DELETE CASCADE)
   - `timestamp`: UTC DateTime index
   - `latitude`, `longitude`: Float constraints `[-90, 90]` and `[-180, 180]`
   - `maximum_wind`: Float (km/h or knots, `>= 0`)
   - `central_pressure`: Float (hPa)
   - `movement_direction`, `movement_speed`: Floats
   - `source`: String (`IMD`, `JTWC`, `NOAA`, `Database`)
3. **Isolation from Predictions**:
   - Predictions are stored in completely separate tables: `predictions`, `track_predictions`, `intensity_predictions`, `ri_predictions` (`backend/app/models/prediction.py`).
   - A `MODEL_PREDICTED` value cannot accidentally become `DATABASE_OBSERVED` because the database schema and orchestrator services enforce write isolation; model outputs are never written to `cyclone_observations`.

---

## 4. Center Detection Provenance

- **Input Resolution**:
  - `prior_obs` is resolved strictly from observations where `timestamp < curr_time`.
  - `dt_hours = max(0.1, (curr_time - prev_ts).total_seconds() / 3600.0)`.
  - When `dt_hours > 12.0` or `> 24.0`, explicit warnings are added to the response.
- **Model Output**:
  - Model predicts relative offsets: `delta_latitude`, `delta_longitude`.
  - Predicted coordinate: `predicted_latitude = prev_lat + delta_latitude`, `predicted_longitude = prev_lon + delta_longitude` (with circular longitude wrapping).
- **Provenance Label**:
  - Valid anchor: `MODEL_PREDICTED_ANCHORED` (Status: `PREDICTED`).
  - No anchor: `FALLBACK_NO_ANCHOR` (Status: `INITIAL_OBSERVATION_NO_ANCHOR`, `latitude = null`, `longitude = null`).
  - **No predicted center is ever labeled `DATABASE_OBSERVED`**.

---

## 5. Intensity Provenance

- **Inputs**: Normalization formulas:
  - `lat_n = curr_lat / 30.0`
  - `lon_n = (curr_lon - 40.0) / 60.0`
  - `year_n = (curr_time.year - 1990.0) / 33.0`
  - `month_n = curr_time.month / 12.0`
- **Output Conversion**: Knots to km/h via `wind_kmh = round(wind_knots * 1.852, 2)`.
- **Classification**: Standard IMD categories (Depression, Deep Depression, Cyclonic Storm, SCS, VSCS, ESCS, Super Cyclonic Storm).
- **Provenance**: Strictly `MODEL_PREDICTED`.

---

## 6. Rapid Intensification (RI) Provenance

- **Inputs**: `[lat/30, (lon-40)/60, wind_knots/150, month/12]`.
- **Model Execution**: PyTorch MLP outputs real sigmoid probability `risk_probability` (verified not hardcoded).
- **Classification**: `Rapid Intensification Expected` (if `prob >= 0.5`) vs `No Rapid Intensification`.
- **Provenance**: Strictly `MODEL_PREDICTED`.
- **Confidence**: `0.0` (uncalibrated).

---

## 7. Track Forecasting Provenance

- **Input Constraints**:
  - Exactly 8 sequential 3-hourly observations from the same cyclone record.
  - Chronologically ordered.
  - Zero synthetic padding in the backend or frontend.
- **Model Output**:
  - PyTorch LSTM generates 16 future steps (+3h through +48h).
  - Output longitude wrapping handles boundary crossings.
- **Provenance**:
  - When obs >= 8: `MODEL_PREDICTED`.
  - When obs < 8: `INSUFFICIENT_OBSERVATIONS` (with `track_forecast = null`).
- **Ground Truth Isolation**: Future predicted points are never inserted into the historical observation sequence.

---

## 8. Orchestrator Provenance

- Unified endpoint `POST /api/v1/ml/forecast` preserves distinct provenance metadata:
  - `provenance.baseline_data`: `DATABASE_OBSERVED` | `REQUEST_OVERRIDE` | `NO_OBSERVATIONS`
  - `provenance.center`: `MODEL_PREDICTED_ANCHORED` | `FALLBACK_NO_ANCHOR`
  - `provenance.intensity`: `MODEL_PREDICTED` | `UNAVAILABLE`
  - `provenance.rapid_intensification`: `MODEL_PREDICTED` | `UNAVAILABLE`
  - `provenance.track_forecast`: `MODEL_PREDICTED` | `INSUFFICIENT_OBSERVATIONS` | `UNAVAILABLE`
- Provenance tags are never collapsed into a generic "AI" label.

---

## 9. Frontend Provenance & Display

- **Dashboard**: Consumes unified response; displays active cyclone parameters, TEST/DEMO seed badge, and uncalibrated confidence text.
- **Cyclone Intelligence**: Distinguishes `MODEL_PREDICTED_ANCHORED` from `DATABASE_OBSERVED`. Displays displacement vectors and anchor time gap without coordinate hallucination.
- **Track Forecast**: Renders genuine 16-point (+3h to +48h) trajectory projections; displays informative insufficient observations notice when fixes < 8.
- **Alerts & Risk**: Single-roundtrip unified forecast; computes risk levels and landfall distance without redundant API calls.
- **Satellite Analysis**: Truthfully presents `"Government/MOSDAC API access not configured"` / `"Awaiting Government API Handshake"`.

---

## 10. Confidence Calibration Audit

- **Backend Model Confidence**: All 4 models return raw `confidence = 0.0`.
- **Calibration Status**: Explicitly **uncalibrated**.
- **Frontend Presentation**: Labeled as `Uncalibrated` or `0.0 (Uncalibrated)`.
- **Unsupported Claims**: Zero false claims of "95% accuracy", "92% confidence", or "validated consensus".

---

## 11. Satellite Provenance Audit

- **Live Connectivity**: Government MOSDAC / INSAT-3D/3DR API credentials are not configured.
- **Provider Status**: Stubs in `backend/app/satellite/provider.py` return structured metadata placeholders with `ARCHIVED` or `AVAILABLE` stub URLs.
- **Frontend Truthfulness**: `app/(main)/satellite-analysis/page.tsx` honestly indicates `"Government/MOSDAC API access not configured"`.

---

## 12. Integrity Risks & Findings

| Risk Category | Check Performed | Audit Finding |
| :--- | :--- | :--- |
| **Observation Pollution** | Model predictions stored in `cyclone_observations`? | **No.** Strict table isolation. |
| **Synthetic Padding** | Client or backend padding observations to 8? | **No.** Removed in Phase 4.8B. |
| **Hardcoded ML Outputs** | RI probability or track forecast hardcoded? | **No.** Dynamically generated by PyTorch models. |
| **Unit Conversion** | Knots to km/h conversion accuracy? | **Verified.** Accurate `knots * 1.852`. |
| **Time Leakage** | Future observations used as prior anchors? | **No.** Strict `obs.timestamp < curr_time` partition. |
| **Fabricated Coordinates** | No-anchor case inventing center lat/lon? | **No.** Returns `null` with `FALLBACK_NO_ANCHOR`. |
| **Fabricated Trajectories** | < 8 obs case inventing future points? | **No.** Returns `null` with `INSUFFICIENT_OBSERVATIONS`. |

**Integrity Finding**: **`NO PROVENANCE INTEGRITY VIOLATION FOUND`**

---

## 13. Files Inspected

- `backend/app/models/cyclone.py`
- `backend/app/models/prediction.py`
- `backend/app/schemas/cyclone.py`
- `backend/app/schemas/ml.py`
- `backend/app/schemas/orchestrator.py`
- `backend/app/services/orchestrator_service.py`
- `backend/app/repositories/cyclone.py`
- `backend/app/ml/service.py`
- `backend/app/ml/center_detection.py`
- `backend/app/ml/intensity.py`
- `backend/app/ml/rapid_intensification.py`
- `backend/app/ml/track.py`
- `backend/app/satellite/provider.py`
- `backend/app/api/routes/ml.py`
- `backend/app/api/routes/cyclones.py`
- `lib/api/client.ts`
- `types/cyclone.ts`
- `app/(main)/dashboard/page.tsx`
- `app/(main)/cyclones/page.tsx`
- `app/(main)/track-forecast/page.tsx`
- `app/(main)/alerts/page.tsx`
- `app/(main)/satellite-analysis/page.tsx`

---

## 14. Final Verdict

# **PROVENANCE STATUS: PASS**
