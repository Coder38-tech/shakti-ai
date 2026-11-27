# Phase 4.6B — Anchored Center Detection Production Integration Report

**Project:** CYCLONE SHAKTI  
**Phase:** 4.6B — Anchored Center Detection Production Integration  
**Date:** 2026-09-25  
**Status:** **COMPLETED**

---

## A. Files Inspected
1. `backend/app/ml/service.py`
2. `backend/app/ml/center_detection.py`
3. `backend/app/api/routes/cyclones.py`
4. `backend/app/api/routes/ml.py`
5. `backend/app/schemas/ml.py`
6. `backend/app/models/cyclone.py`
7. `backend/app/repositories/base.py`
8. `backend/app/repositories/cyclone.py`
9. `backend/app/services/ingestion_service.py`
10. `backend/tests/test_anchored_center_integration.py`
11. `backend/tests/test_ml.py`
12. `backend/tests/test_e2e.py`
13. `backend/tests/test_data_layer.py`

---

## B. Files Modified
1. `backend/app/repositories/cyclone.py`:
   - Enhanced `get_latest_prior_observation` to enforce valid geographic coordinate bounds (`-90° <= lat <= 90°`, `-180° <= lon <= 180°`), non-null checks, and finite float filtering (`not math.isnan()` / `not math.isinf()`).
2. `backend/app/api/routes/ml.py`:
   - Refined `predict_center` warning text format for observation gaps exceeding 24 hours.
3. `backend/tests/test_anchored_center_integration.py`:
   - Corrected session factory reference to `AsyncSessionLocal`, added async table initialization fixture, and updated test functions to use `@pytest.mark.anyio`.

---

## C. Files Created
1. `backend/models/center_detector/phase_4_6B_integration_report.json`
2. `backend/models/center_detector/phase_4_6B_integration_report.md`

---

## D. Database Lookup Implementation
- Database access uses the existing `RepositoryCyclone` (`backend/app/repositories/cyclone.py`).
- Query enforces strict partition/cyclone isolation via `CycloneObservationModel.cyclone_id == cyclone_id`.
- Enforces antecedent temporal ordering: `CycloneObservationModel.timestamp < before_timestamp`.
- Orders by `CycloneObservationModel.timestamp.desc()` and retrieves the latest valid observation.

---

## E. Previous-Observation Selection Logic
1. Filters out any records where `latitude` or `longitude` is `None`, `NaN`, `Inf`, or out of valid physical ranges.
2. Selects the most recent valid observation strictly prior to the query timestamp.
3. Never uses future observations, observations from other cyclones, or the current query observation itself.

---

## F. Delta-Time Calculation
- Elapsed time between the antecedent observation and the target observation is calculated via:
  $$\Delta t_{\text{hours}} = \frac{(\text{current\_timestamp} - \text{previous\_timestamp}).\text{total\_seconds}()}{3600.0}$$
- Timezone awareness is normalized so UTC and naive timestamps do not conflict.
- Operational warnings are attached when $\Delta t > 12\text{h}$ or $\Delta t > 24\text{h}$.

---

## G. First-Observation / No-Anchor Fallback Behavior
- If no antecedent observation exists in the database for the cyclone (initial cyclogenesis):
  - Model prediction is not run.
  - No synthetic/fabricated coordinates are generated.
  - Returns `source = "FALLBACK_NO_ANCHOR"`.
  - Returns `status = "INITIAL_OBSERVATION_NO_ANCHOR"`.
  - Coordinates set to `null` (`latitude = null`, `longitude = null`).
  - Returns `confidence = 0.0` and an explicit diagnostic warning.

---

## H. Provenance Behavior
Every center response includes explicit provenance:
- `MODEL_PREDICTED_ANCHORED`: Antecedent geographic anchor available; `AnchoredCenterDetector` estimated the displacement vector.
- `DATABASE_OBSERVED`: Direct authoritative database observation.
- `FALLBACK_NO_ANCHOR`: Antecedent geographic anchor missing; fallback triggered.

---

## I. Dateline Handling
- Circular longitude wrapping is maintained across $[-180^\circ, 180^\circ]$:
  $$\text{wrapped\_lon} = ((\text{pred\_lon} + 180^\circ) \pmod{360^\circ}) - 180^\circ$$
- Tested and verified at boundary transitions (e.g. $+179.8^\circ$ and $-179.8^\circ$).

---

## J. Test Results (`test_anchored_center_integration.py`)

```text
============================= test session starts =============================
platform win32 -- Python 3.14.2, pytest-9.1.1, pluggy-1.6.0
plugins: anyio-4.12.1, langsmith-0.12.2
collected 6 items

backend/tests/test_anchored_center_integration.py::test_1_multiple_historical_observations[asyncio] PASSED [ 16%]
backend/tests/test_anchored_center_integration.py::test_2_first_observation_fallback[asyncio] PASSED [ 33%]
backend/tests/test_anchored_center_integration.py::test_3_interleaved_cyclones_zero_leakage[asyncio] PASSED [ 50%]
backend/tests/test_anchored_center_integration.py::test_4_dateline_wrapping[asyncio] PASSED [ 66%]
backend/tests/test_anchored_center_integration.py::test_5_missing_or_invalid_coordinate_handling[asyncio] PASSED [ 83%]
backend/tests/test_anchored_center_integration.py::test_6_large_time_gap_metadata_and_warnings[asyncio] PASSED [100%]

============================== 6 passed in 7.06s ==============================
```

---

## K. API Smoke-Test Results

| Endpoint | Method | Status | Result / Output |
| :--- | :---: | :---: | :--- |
| `/api/v1/health` | GET | **200 OK** | System status: `operational` |
| `/api/v1/models` | GET | **200 OK** | 4 registered models (`CenterDetection-v1`, `IntensityEstimation-v1`, `TrackForecasting-v1`, `RIPrediction-v1`) |
| `/api/v1/ml/status` | GET | **200 OK** | All 4 models loaded and operational |
| `/api/v1/cyclones` | GET | **200 OK** | Returned cyclone catalogue |
| `/api/v1/ml/predict/intensity` | POST | **200 OK** | Category classification returned |
| `/api/v1/ml/predict/ri` | POST | **200 OK** | RI probability and classification returned |
| `/api/v1/ml/predict/track` | POST | **200 OK** | 16-step 3-hourly forecast points returned |
| `/api/v1/ml/predict/center` (Anchored) | POST | **200 OK** | `MODEL_PREDICTED_ANCHORED` with valid lat/lon |
| `/api/v1/ml/predict/center` (Fallback) | POST | **200 OK** | `FALLBACK_NO_ANCHOR` with null lat/lon & confidence 0.0 |

---

## L. Existing ML Regression-Test Results
- `backend/tests/test_ml.py`: **3 PASSED** in 7.07s
- `backend/tests/test_data_layer.py`: **1 PASSED** in 0.76s

---

## M. Checkpoint Hashes Before vs After

| Checkpoint File | Size (Bytes) | SHA-256 Before | SHA-256 After | Integrity Status |
| :--- | :---: | :---: | :---: | :---: |
| `anchored_best_candidate.pt` | 45,131,907 | `19876F9F6A4C510FD0BA01BFC5265AD7F9BB02487A0EDDCD99865D39565EABBD` | `19876F9F6A4C510FD0BA01BFC5265AD7F9BB02487A0EDDCD99865D39565EABBD` | **EXACT MATCH** |
| `best_candidate.pt` | 44,802,123 | `4498A7E76E05B2428BAE717D0EF6349323D13183D03E54118C4D40E0C2F3DA18` | `4498A7E76E05B2428BAE717D0EF6349323D13183D03E54118C4D40E0C2F3DA18` | **EXACT MATCH** |
| `best.pt` | 44,780,811 | `56D075E2D255E0D08C53B241B2313BCE99D29AA9F6B8C556B835EB3A646C9667` | `56D075E2D255E0D08C53B241B2313BCE99D29AA9F6B8C556B835EB3A646C9667` | **EXACT MATCH** |

---

## N. Scientific Constraints & Remaining Limitations
1. **Confidence Uncalibrated:** Model confidence outputs remain uncalibrated (`0.0`).
2. **Kinematic Anchor Requirement:** The model operates on relative displacements from an antecedent geographic fix; initial cyclogenesis requires an authoritative external/database observation.
3. **Observation Gap Variance:** Intervals where $\Delta t > 24\text{h}$ exhibit higher variance, as reflected in operational warning flags.
4. **No Operational Satellite Ingestion:** Input multi-spectral tensors are supplied via API payload; live government/MOSDAC satellite feeds are not connected.

---

## O. Completion Statement
**Phase 4.6B is 100% COMPLETE and VERIFIED.**  
All 6 integration test cases, ML smoke tests, repository methods, and checkpoint integrity checks passed successfully.
