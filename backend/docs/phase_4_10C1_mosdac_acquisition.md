# PHASE 4.10C-1: AUTOMATED MOSDAC INSAT-3DS ACQUISITION ADAPTER REPORT

## 1. Executive Summary
- **Phase**: 4.10C-1 — Automated MOSDAC INSAT-3DS Acquisition Adapter
- **Objective**: Implement a secure, atomic, single-product automated acquisition adapter for official ISRO MOSDAC INSAT-3DS L1B Standard HDF5 satellite products.
- **Status**: **PASS**

> [!IMPORTANT]
> **Operational Scope & Scientific Disclaimer**:
> This phase implements a single-product automated acquisition adapter. It does not implement scheduled/background MOSDAC polling (which is slated for Phase 4.10C-2).
> Successful acquisition does not establish scientific accuracy of the downstream ML predictions.

---

## 2. Architecture & Ingestion Flow

```
+---------------------------------------------------------------------------------+
|                       MOSDACProductRequest / Ingestion Trigger                  |
|    - Dataset ID: 3SIMG_L1B_STD                                                  |
|    - Observation Datetime / Filename                                            |
|    - Destination Directory                                                      |
+---------------------------------------------------------------------------------+
                                       |
                                       v
+---------------------------------------------------------------------------------+
|                         Duplicate Prevention Probe                              |
|    - Searches download_dir and raw archive paths                                |
|    - If valid HDF5 matches -> returns AcquisitionStatus.ALREADY_AVAILABLE        |
+---------------------------------------------------------------------------------+
                                       | (If file absent / force download)
                                       v
+---------------------------------------------------------------------------------+
|                  Secure MOSDAC Authentication & Session Handling                |
|    - Ingests MOSDAC_USERNAME & MOSDAC_PASSWORD from environment                 |
|    - Zero plaintext credentials logged or exposed in exceptions                 |
+---------------------------------------------------------------------------------+
                                       |
                                       v
+---------------------------------------------------------------------------------+
|                       Staged Atomic Download (*.h5.part)                        |
|    - Streamed chunk download with max-size guard (500MB)                        |
|    - On network/write failure: partial file cleaned up immediately              |
+---------------------------------------------------------------------------------+
                                       |
                                       v
+---------------------------------------------------------------------------------+
|                       HDF5 Structural & Scientific Validation                   |
|    - Validates genuine HDF5 header and non-empty status                         |
|    - Required Datasets: /IMG_TIR1, /IMG_WV, /IMG_VIS, /Latitude, /Longitude     |
|    - Calibration LUTs: /IMG_TIR1_TEMP, /IMG_WV_TEMP, /IMG_VIS_ALBEDO           |
|    - Extracts Satellite (INSAT-3DS), Sensor (IMAGER), Product (L1B Standard)   |
|    - Extracts UTC Observation Timestamp from root metadata                      |
+---------------------------------------------------------------------------------+
                                       |
                                       v
+---------------------------------------------------------------------------------+
|                    SHA256 Calculation & Atomic File Promotion                   |
|    - Computes deterministic SHA256 checksum                                     |
|    - Promotes *.h5.part -> *.h5 atomically                                      |
+---------------------------------------------------------------------------------+
                                       |
                                       v
+---------------------------------------------------------------------------------+
|                   AcquisitionMetadata & Direct Parser Handoff                   |
|    - Direct handoff to real_mosdac_parser.parse_file()                          |
|    - Direct handoff to satellite_adapter.process_hdf5_file()                    |
+---------------------------------------------------------------------------------+
```

---

## 3. Configuration & Security Implementation

### 3.1 Credential Protection
- Credentials loaded exclusively from `MOSDAC_USERNAME` and `MOSDAC_PASSWORD` environment variables or `app.core.config.Settings`.
- Zero credentials committed in repository source code or test fixtures.
- Custom exception wrappers sanitize messages against any inadvertent token or password exposure.

### 3.2 Dataset Configuration
- **Dataset ID**: `3SIMG_L1B_STD` (Default).
- **Target Satellite**: INSAT-3DS.
- **Sensor**: IMAGER (Multi-spectral: TIR-1, TIR-2, MIR, WV, VIS, SWIR).
- **Processing Level**: L1B Standard.
- **Destination Storage**: `backend/data/raw/satellite_samples/` (and fallback `satellite samples/`).

---

## 4. File Validation & Integrity Guarantees

### 4.1 HDF5 Structure Checks
1. **Dataset Existence**: Verifies that `/IMG_TIR1`, `/IMG_WV`, `/IMG_VIS`, `/Latitude`, and `/Longitude` exist.
2. **Navigation Matrices**: Verifies 2D grid dimensions, scale factors, fill values, and non-empty valid coordinate pixels.
3. **Calibration Inspection**: Verifies presence of lookup tables (`/IMG_TIR1_TEMP`, `/IMG_WV_TEMP`, `/IMG_VIS_ALBEDO`).
4. **Metadata Extraction**: Extracts observation timestamp in UTC directly from root metadata (e.g., `25-SEP-2026T23:30:27.693`).

### 4.2 Duplicate Handling
When a requested product is already present in the local repository:
1. Validates the existing file's HDF5 structure.
2. Computes its SHA256 hash.
3. Returns `AcquisitionMetadata` with `status: ALREADY_AVAILABLE`.
4. Prevents duplicate network downloads and preserves filesystem immutability.

---

## 5. Verification & Test Results

### 5.1 Test Execution
- **Unit & Integration Suite**: `backend/tests/test_mosdac_acquisition.py` (11/11 Passed).
- **Full Regression Suite**: 50/50 Passed across:
  - `test_mosdac_acquisition.py`
  - `test_real_mosdac_parser.py`
  - `test_satellite_adapter.py`
  - `test_real_mosdac_orchestrator.py`
  - `test_unified_orchestrator.py`

### 5.2 Artifact & Model Checkpoint Protection
| Artifact / Checkpoint | Expected SHA256 | Verified Post-Phase SHA256 | Status |
| :--- | :--- | :--- | :--- |
| `3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5` | `28870c244a987b4b98ab6affe10e5bdd34ad422471bd2c2aba8c1544954e4e08` | `28870c244a987b4b98ab6affe10e5bdd34ad422471bd2c2aba8c1544954e4e08` | **UNMODIFIED** |
| `models/center_detector/best.pt` | `56d075e2d255e0d08c53b241b2313bce99d29aa9f6b8c556b835eb3a646c9667` | `56d075e2d255e0d08c53b241b2313bce99d29aa9f6b8c556b835eb3a646c9667` | **UNMODIFIED** |
| `models/center_detector/best_candidate.pt` | `4498a7e76e05b2428bae717d0ef6349323d13183d03e54118c4d40e0c2f3da18` | `4498a7e76e05b2428bae717d0ef6349323d13183d03e54118c4d40e0c2f3da18` | **UNMODIFIED** |
| `models/center_detector/anchored_best_candidate.pt` | `19876f9f6a4c510fd0ba01bfc5265ad7f9bb02487a0eddcd99865d39565eabbd` | `19876f9f6a4c510fd0ba01bfc5265ad7f9bb02487a0eddcd99865d39565eabbd` | **UNMODIFIED** |
| `models/intensity/best.pt` | `1d43bdf71bedcdb649629b854ea7451c8a439c3bd5f01650b3ffa89f55fce02f` | `1d43bdf71bedcdb649629b854ea7451c8a439c3bd5f01650b3ffa89f55fce02f` | **UNMODIFIED** |
| `models/rapid_intensification/best.pt` | `1501b3de4e56a2a1f69c10d7879f1daed41b96145ce6f4307f11b0b88513e1df` | `1501b3de4e56a2a1f69c10d7879f1daed41b96145ce6f4307f11b0b88513e1df` | **UNMODIFIED** |
| `models/track_predictor/best.pt` | `cda673b6b4bb47401dc7addd19aeb64ad7083f6ee5804a320c3f3b151d61c78f` | `cda673b6b4bb47401dc7addd19aeb64ad7083f6ee5804a320c3f3b151d61c78f` | **UNMODIFIED** |
