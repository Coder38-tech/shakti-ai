# Cyclone SHAKTI — Phase 4.7A Unified ML Orchestration Audit Report

**Audit Date:** September 25, 2026  
**Status:** Completed (Inspection Only)  
**System:** SHAKTI AI / IMD & IBTrACS Operational Cyclone Intelligence  

---

## 1. Files Inspected

### Backend ML Core
- `backend/app/ml/service.py` — High-level ML model loading & prediction interfaces
- `backend/app/ml/center_detection.py` — `ResNet18_4Channel` and `AnchoredResNet18_4Channel`
- `backend/app/ml/intensity.py` — `IntensityEstimator` (MLP wind speed estimation)
- `backend/app/ml/rapid_intensification.py` — `RIPredictor` (Binary classifier MLP)
- `backend/app/ml/track.py` — `TrackPredictor` (LSTM sequence forecasting)
- `backend/app/ml/base.py` — `BaseCycloneModel` abstract interface

### Database & Repository Layer
- `backend/app/models/cyclone.py` — `CycloneModel`, `CycloneObservationModel`
- `backend/app/models/prediction.py` — `PredictionModel`, `TrackPredictionModel`, `IntensityPredictionModel`, `RIPredictionModel`
- `backend/app/models/registry.py` — `ModelRegistryModel`
- `backend/app/repositories/cyclone.py` — `RepositoryCyclone` (prior observation queries with strict time boundaries)
- `backend/app/repositories/base.py` — Generic async SQLAlchemy repository pattern
- `backend/app/services/ingestion_service.py` — Periodic IBTrACS/IMD ingestion loop

### API Routes & Schemas
- `backend/app/api/routes/ml.py` — `/predict/center`, `/predict/intensity`, `/predict/ri`, `/predict/track`, `/status`
- `backend/app/api/routes/cyclones.py` — `/cyclones/`, `/cyclones/{id}`
- `backend/app/api/routes/models.py` — `/models/` registry and live model mapping
- `backend/app/api/routes/health.py` — `/health/` component health check
- `backend/app/api/routes/ai.py` & `backend/app/ai/state.py` — Phase 5 Agent State definitions
- `backend/app/schemas/ml.py` — Pydantic request/response schemas for ML inference

### Frontend Consumption
- `lib/api/client.ts` — Centralized frontend API client abstraction
- `types/cyclone.ts` — TypeScript definitions for cyclones, predictions, tracks, metrics
- `app/(main)/track-forecast/page.tsx` — Track trajectory & expanding cone visualization
- `app/(main)/live-analysis/page.tsx` — Satellite imagery upload & operational analysis
- `app/(main)/model-performance/page.tsx` — Model registry & validation dashboard
- `app/(main)/dashboard/page.tsx` — Operational overview map & storm cards

---

## 2. Existing Architecture & ML Service Audit

In `backend/app/ml/service.py`:
- **Model Instantiation:**
  - `center_detector = AnchoredCenterDetector()` (loads `models/center_detector/anchored_best_candidate.pt`)
  - `intensity_estimator = IntensityEstimator()` (loads `models/intensity/best.pt`)
  - `ri_predictor = RIPredictor()` (loads `models/rapid_intensification/best.pt`)
  - `track_predictor = TrackPredictor()` (loads `models/track_predictor/best.pt`)
- **Execution Mode:** Models are executed strictly in isolation. Each prediction method (`get_center_detection`, `get_intensity_estimation`, `get_rapid_intensification`, `get_track_prediction`) accepts disparate tensor/primitive signatures.
- **Orchestration Method:** **None exists** in `service.py`. There is no method that takes a unified cyclone state and coordinates multi-model execution.
- **State Sharing:** Predictions do **not** share a common input/state object.
- **Persistence:** `service.py` does not perform persistence. Route handlers in `ml.py` perform partial persistence into `PredictionModel`, but `predict_center` currently has no persistence logic.
- **Provenance:** Provenance is only explicitly emitted by the Anchored Center pipeline (`MODEL_PREDICTED_ANCHORED` vs `FALLBACK_NO_ANCHOR`). Intensity, RI, and Track endpoints return static `ModelStatus` without explicit provenance provenance tags.

---

## 3. Comprehensive Model Dependency Table

| Model | Input Features | Feature Normalization | Output | Can Feed Other Model? | Current API Endpoint |
|---|---|---|---|:---:|---|
| **Anchored Center Detector** | • 4-channel image `(1, 4, 128, 128)`<br>• Kinematic Prior `(1, 3)` `[lat, lon, dt]` | • Visual: native sensor float<br>• Prior: `lat/90.0`, `lon/180.0`, `dt/24.0` | `latitude`, `longitude`, `delta_lat`, `delta_lon`, `source`, `status` | ⚠️ **Conditional Only**: Can feed coordinates to Intensity/RI if tagged as model-predicted. **MUST NOT** feed Track as observed ground-truth. | `POST /api/v1/ml/predict/center`<br>`POST /api/v1/ml/center-detection` |
| **Intensity Estimator** | 4 Tabular Features: `[latitude, longitude, year, month]` | `lat/30.0`, `(lon-40.0)/60.0`, `(year-1990.0)/33.0`, `month/12.0` | `maximum_wind_kmh`, `classification`, `confidence: 0.0` | ✅ **Yes**: Output wind speed can be used as contextual feature for RI or track visualization. | `POST /api/v1/ml/predict/intensity` |
| **Rapid Intensification (RI)** | 4 Tabular Features: `[latitude, longitude, wind_knots, month]` | `lat/30.0`, `(lon-40.0)/60.0`, `wind/150.0`, `month/12.0` | `risk_probability`, `is_ri_expected`, `classification`, `confidence: 0.0` | ❌ **Terminal**: Output is an operational risk probability; does not feed other numerical models. | `POST /api/v1/ml/predict/ri` |
| **Track Predictor** | 8 Historical 3-Hourly Observations: `(1, 8, 4)` `[lat, lon, wind, pressure]` | `lat/30.0`, `(lon-40.0)/60.0`, `wind/150.0`, `(pressure-900.0)/150.0` | 16 Forecast Points (+3h to +48h): `[lead_hours, latitude, longitude, confidence]` | ❌ **Terminal**: Output is a geographic trajectory sequence. | `POST /api/v1/ml/predict/track` |

---

## 4. Database & Temporal Flow

- **Observation Storage:** `cyclone_observations` stores individual timestamped records (`timestamp`, `latitude`, `longitude`, `maximum_wind`, `central_pressure`, `movement_direction`, `movement_speed`, `source`).
- **Prior Observation Retrieval:** `cyclone_repo.get_latest_prior_observation(db, cyclone_id, before_timestamp)` strictly queries observations prior to the specified timestamp, preventing future-leakage across storms.
- **Predictions Storage:** `predictions` acts as the parent record linked to `cyclone_id`, with child tables `track_predictions`, `intensity_predictions`, and `ri_predictions`. Center predictions currently do not have a dedicated child table.
- **Unified Cyclone State:** No database view or unified table represents the combined multi-model state.

---

## 5. API Flow & Frontend Consumption

- **Existing Backend Endpoints:**
  - `GET /api/v1/health`
  - `GET /api/v1/models`
  - `GET /api/v1/ml/status`
  - `GET /api/v1/cyclones`, `GET /api/v1/cyclones/{id}`
  - `POST /api/v1/ml/predict/center`
  - `POST /api/v1/ml/predict/intensity`
  - `POST /api/v1/ml/predict/ri`
  - `POST /api/v1/ml/predict/track`
- **Frontend Assembly Behavior:**
  - `lib/api/client.ts` implements client-side synthesis: `getTrackForecast` fetches the cyclone's historical observations from `/cyclones/{id}`, synthetically pads to 8 points if needed, and calls `POST /ml/predict/track`.
  - `getRIPrediction` fetches cyclone details from `/cyclones/{id}` and calls `POST /ml/predict/ri`.
  - `LiveAnalysisPage` calls `apiClient.predictAll(formData)` which targets `/ml/predict` (a legacy un-orchestrated endpoint).

---

## 6. Scientific & Architectural Risks

1. **Risk of Error Cascading (Center $\rightarrow$ Track):**
   - *Issue:* Feeding predicted center coordinates into the TrackPredictor as if they were verified historical observations violates model distribution assumptions. The LSTM track model was trained on official best-track series (IBTrACS/IMD).
   - *Requirement:* Track predictions must use verified historical database observations. If a predicted center is displayed on the map, it must be flagged with `source: MODEL_PREDICTED_ANCHORED` and distinct visual styling.

2. **Track History Sequence Requirement ($N=8$):**
   - *Issue:* Track model strictly requires 8 sequential 3-hourly observations. Initial-genesis storms (<24h active) cannot supply 8 real observations.
   - *Requirement:* The orchestrator must handle cyclones with $<8$ observations via deterministic backward interpolation or explicit status `PARTIAL_HISTORY_FORECAST_UNAVAILABLE`, without crashing.

3. **Uncalibrated Confidence Metrics:**
   - *Issue:* All 4 PyTorch models output uncalibrated logits or point estimates. Emitting synthetic confidence percentages (e.g., 94%) is scientifically misleading.
   - *Requirement:* Confidence must remain `0.0` or be explicitly documented as `uncalibrated` until formal conformal prediction or temperature scaling is applied.

4. **Temporal Gap Degradation:**
   - *Issue:* Anchored Center Detector models local displacement. When $\Delta t > 12\text{h}$ or $>24\text{h}$, displacement errors scale non-linearly.
   - *Requirement:* Maintain warnings in the response payload when $\Delta t > 12\text{h}$ and $\Delta t > 24\text{h}$.

---

## 7. Answers to Specific Audit Questions

- **A. Is unified orchestration already present?**  
  No. Models operate in complete isolation; frontend performs ad-hoc client-side composition.
- **B. What exact layer is missing?**  
  A centralized **`OrchestrationService`** and a unified endpoint (`POST /api/v1/ml/forecast` or `POST /api/v1/ml/orchestrate`).
- **C. Can existing models be orchestrated without changing trained architectures?**  
  **Yes, 100%.** No retraining, weight changes, or architecture modifications are needed.
- **D. What inputs would the orchestrator need?**  
  `cyclone_id: str`, optional `current_timestamp: datetime`, optional `image: Tensor/Array`, optional override coordinates.
- **E. What outputs should it produce?**  
  A unified `CycloneForecastResponse` containing `center`, `intensity`, `rapid_intensification`, `track_forecast`, `metadata`, and `provenance`.
- **F. Which outputs should remain independent?**  
  Existing standalone endpoints (`/predict/center`, `/predict/intensity`, `/predict/ri`, `/predict/track`) must remain completely intact.
- **G. Which predictions can safely depend on observed data?**  
  All models can safely consume observed data from `cyclone_observations` (coordinates, wind speed, pressure, season/month).
- **H. Which predictions must NOT be chained together without retraining?**  
  Predicted Center must **NOT** replace historical sequence observations in the Track LSTM.
- **I. What should happen when center detection has no anchor?**  
  Emit `source: FALLBACK_NO_ANCHOR`, `status: INITIAL_OBSERVATION_NO_ANCHOR`, `latitude: null`, `longitude: null`, and proceed with intensity/track using known baseline data.
- **J. What should happen when observations have large time gaps?**  
  Compute exact $\Delta t$, execute anchored model, and append explicit warnings to the unified response payload.

---

## 8. Proposed Phase 4.7B Implementation Plan (Minimal & Non-Breaking)

1. **Create Schemas:** `backend/app/schemas/orchestrator.py` defining `UnifiedForecastRequest` and `UnifiedForecastResponse`.
2. **Create Orchestration Service:** `backend/app/services/orchestrator_service.py` wrapping:
   - Prior observation & history retrieval from DB
   - Anchored center detection with fallback
   - Intensity estimation
   - Rapid intensification risk evaluation
   - 48-hour track forecasting (with sequence validation)
   - Assembly of unified state with full provenance tagging
3. **Expose Unified Endpoint:** In `backend/app/api/routes/ml.py`, add `POST /api/v1/ml/forecast` (and alias `/orchestrate`).
4. **Preserve All Existing Contracts:** Existing routes, checkpoints, models, and frontend remain 100% operational.

---

## 9. File Modification Boundary for Phase 4.7B

### Files to Create in Phase 4.7B:
- `backend/app/schemas/orchestrator.py`
- `backend/app/services/orchestrator_service.py`
- `backend/tests/test_unified_orchestrator.py`

### Files to Update in Phase 4.7B:
- `backend/app/api/routes/ml.py` (add unified endpoint)
- `backend/app/main.py` (no changes needed if ml router is already mounted)

### Files FORBIDDEN to Modify:
- ❌ All model checkpoints in `models/*`
- ❌ `backend/app/ml/center_detection.py`
- ❌ `backend/app/ml/intensity.py`
- ❌ `backend/app/ml/rapid_intensification.py`
- ❌ `backend/app/ml/track.py`
- ❌ `backend/app/models/cyclone.py`
- ❌ `backend/app/models/prediction.py`
- ❌ Frontend source files (during Phase 4.7B backend implementation)

---
*Audit completed under strict inspection-only constraints. System is ready for Phase 4.7B planning.*