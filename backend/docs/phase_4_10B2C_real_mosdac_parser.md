# CYCLONE SHAKTI — PHASE 4.10B-2C REPORT
## REAL MOSDAC / INSAT-3DS HDF5 PARSER IMPLEMENTATION & VALIDATION

**Execution Date**: 2026-09-26  
**Mode**: IMPLEMENTATION + STRICT VALIDATION  
**Status**: **PASS — REAL DATA INFERENCE VERIFIED**

---

## 1. IMPLEMENTATION SUMMARY

Phase 4.10B-2C implements a dedicated, high-performance offline parser for real MOSDAC INSAT-3DS L1B Standard HDF5 satellite products (`backend/app/satellite/hdf5_parser.py`).

The parser performs:
1. **Read-only discovery** of real multi-spectral channels and navigation tables without modifying raw files.
2. **Anchor-guided geographic windowing** centered on verified database coordinates.
3. **Multi-resolution spatial co-registration** aligning 4 km IR/WV channels and 1 km VIS channels into an identical $500\text{ km} \times 500\text{ km}$ spatial footprint.
4. **Physical calibration lookup table (LUT) mapping** converting raw digital numbers (DN) to Brightness Temperature ($T_B$ in Kelvin) and Albedo (%).
5. **Deterministic radiometric normalization** producing finite, bounded float32 values in $[0.0, 1.0]$.
6. **Zero-filling of PMW channel** satisfying the 4-channel model tensor contract with honest provenance tagging.
7. **End-to-end integration** with the existing `AnchoredCenterDetector` without retraining or modifying checkpoints.

---

## 2. ACTUAL HDF5 DATASETS USED

| Channel / Quantity | HDF5 Dataset Path | Native Shape | Native Resolution | Calibration LUT Dataset | Physical Quantity & Units |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Thermal IR (TIR)** | `/IMG_TIR1` | `(1, 2816, 2805)` | 4.0 km | `/IMG_TIR1_TEMP` | Brightness Temp ($T_B$, Kelvin) |
| **Water Vapor (WV)** | `/IMG_WV` | `(1, 2816, 2805)` | 4.0 km | `/IMG_WV_TEMP` | Brightness Temp ($T_B$, Kelvin) |
| **Visible (VIS)** | `/IMG_VIS` | `(1, 11264, 11220)` | 1.0 km | `/IMG_VIS_ALBEDO` | Albedo / Reflectance (%) |
| **Microwave (PMW)**| *None (Unavailable)* | — | — | — | **Zero-filled** (Zeros tensor) |
| **Latitude Grid** | `/Latitude` | `(2816, 2805)` | 4.0 km | Attributes: `scale_factor=0.01` | Degrees North ($^\circ\text{N}$) |
| **Longitude Grid** | `/Longitude` | `(2816, 2805)` | 4.0 km | Attributes: `scale_factor=0.01` | Degrees East ($^\circ\text{E}$) |

---

## 3. CALIBRATION PROCEDURE

Raw pixel values are stored as 10-bit integers (DN $\in [0, 1023]$). The parser uses the official precomputed 1024-element lookup tables stored within the HDF5 product:
- **IR Calibration**:
  $$T_B(\text{TIR1}) = \text{IMG\_TIR1\_TEMP}[\text{DN}_{\text{TIR1}}]$$
  Valid range: $180.0\text{ K} \le T_B \le 340.0\text{ K}$. Missing/fill values ($999.0\text{ K}$) are sanitized to the domain mean.
- **Water Vapor Calibration**:
  $$T_B(\text{WV}) = \text{IMG\_WV\_TEMP}[\text{DN}_{\text{WV}}]$$
  Valid range: $180.0\text{ K} \le T_B \le 330.0\text{ K}$.
- **Visible Calibration**:
  $$\text{Albedo}(\text{VIS}) = \text{IMG\_VIS\_ALBEDO}[\text{DN}_{\text{VIS}}]$$
  Valid range: $0.0\% \le \text{Albedo} \le 100.0\%$.

---

## 4. NAVIGATION & GEOGRAPHIC CROP METHOD

1. **Coordinate Grids**: `/Latitude` and `/Longitude` are loaded dynamically using the file's scale factor ($0.01$).
2. **Anchor Index Discovery**: Given anchor coordinates $(\text{lat}_0, \text{lon}_0)$, the Euclidean distance in coordinate space is minimized over all non-fill pixels:
   $$(r_0, c_0) = \arg\min_{r, c} \left[ (\text{lat}[r, c] - \text{lat}_0)^2 + (\text{wrap}(\text{lon}[r, c] - \text{lon}_0))^2 \right]$$
   For Bay of Bengal anchor $(15.40^\circ\text{N}, 86.30^\circ\text{E})$, lookup identified pixel $(r_0=991, c_0=1516)$ corresponding to $(15.41^\circ\text{N}, 86.29^\circ\text{E})$ (error: $0.0141^\circ \approx 1.5\text{ km}$).
3. **500 km Extent Windowing**:
   - $4\text{ km}$ IR/WV grid: $128 \times 128$ window $[r_0 - 64 : r_0 + 64, c_0 - 64 : c_0 + 64]$
   - $1\text{ km}$ VIS grid: $512 \times 512$ window $[4r_0 - 256 : 4r_0 + 256, 4c_0 - 256 : 4c_0 + 256]$

---

## 5. MULTI-RESOLUTION CO-REGISTRATION

Because VIS ($1\text{ km}$) has $4\times$ higher spatial resolution than IR/WV ($4\text{ km}$), extracting a $512 \times 512$ pixel patch from the VIS array covers the exact identical geographic footprint on the Earth's surface as the $128 \times 128$ IR/WV window.

The calibrated $512 \times 512$ VIS patch is resampled to $128 \times 128$ using area-averaging interpolation (`F.interpolate(mode='area')`), guaranteeing pixel-for-pixel co-registration across all 4 channels:
$$\text{Spatial Shape}(\text{IR}) = \text{Spatial Shape}(\text{WV}) = \text{Spatial Shape}(\text{VIS}) = \text{Spatial Shape}(\text{PMW}) = 128 \times 128$$

---

## 6. NORMALIZATION STRATEGY

To preserve physical radiometric information while matching the $[0.0, 1.0]$ float32 expectation of the model:
- **IR Channel (Index 0)**:
  $$\text{IR}_{\text{norm}} = \text{clip}\left(\frac{T_B(\text{TIR1}) - 180.0}{340.0 - 180.0}, 0.0, 1.0\right)$$
- **WV Channel (Index 1)**:
  $$\text{WV}_{\text{norm}} = \text{clip}\left(\frac{T_B(\text{WV}) - 180.0}{330.0 - 180.0}, 0.0, 1.0\right)$$
- **VIS Channel (Index 2)**:
  $$\text{VIS}_{\text{norm}} = \text{clip}\left(\frac{\text{Albedo}(\text{VIS})}{100.0}, 0.0, 1.0\right)$$
- **PMW Channel (Index 3)**:
  $$\text{PMW}_{\text{norm}} = 0.0 \quad (\text{zeros layer})$$

---

## 7. PMW HANDLING & PROVENANCE

- **Physical Reality**: The INSAT-3DS payload does not carry a passive microwave instrument.
- **Implementation Policy**: Channel index 3 is explicitly zero-filled (`torch.zeros((128, 128))`).
- **Truthful Provenance**:
  - `provenance = "REAL_MOSDAC_INSAT3DS"`
  - `pmw_status = "ZERO_FILLED"`
  - Explicit warning attached: *"PMW channel unavailable in INSAT-3DS geostationary product; channel zero-filled to satisfy model tensor contract."*
  - The channel is **never** labeled as `OBSERVED`.

---

## 8. REAL FILE VALIDATION RESULTS

Validation executed on the actual file on disk:
- **File**: `backend/data/raw/satellite samples/3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5`
- **File Size**: `423,544,338 bytes` (403.92 MB)
- **SHA256**: `28870c244a987b4b98ab6affe10e5bdd34ad422471bd2c2aba8c1544954e4e08`
- **Parse Execution Time**: `1825.01 ms`

### Tensor Verification Metrics:
- **Shape**: `(1, 4, 128, 128)`
- **Dtype**: `torch.float32`
- **Finite Check**: `has_nan = False`, `has_inf = False`
- **Global Range**: Min $= 0.0$, Max $= 0.7343$, Mean $= 0.2884$

### Per-Channel Breakdown:
| Channel | Min | Max | Mean | Physical Range / Status |
| :--- | :--- | :--- | :--- | :--- |
| **IR (Channel 0)** | 0.3022 | 0.7343 | 0.7180 | $T_B: 228.35\text{ K} - 297.49\text{ K}$ |
| **WV (Channel 1)** | 0.2799 | 0.4554 | 0.4354 | $T_B: 221.98\text{ K} - 248.30\text{ K}$ |
| **VIS (Channel 2)** | 0.0000 | 0.0000 | 0.0000 | Night scan ($23:30\text{ UTC} / 05:00\text{ IST}$) |
| **PMW (Channel 3)** | 0.0000 | 0.0000 | 0.0000 | `ZERO_FILLED` |

---

## 9. MODEL INFERENCE VALIDATION

The parsed real satellite tensor was passed directly to the unmodified `AnchoredCenterDetector` (`backend/models/center_detector/anchored_best_candidate.pt`) with anchor $(15.40^\circ\text{N}, 86.30^\circ\text{E})$ and $\Delta t = 3.0\text{ h}$:

| Inference Metric | Result |
| :--- | :--- |
| **Inference Status** | **SUCCESS** |
| **Inference Latency** | `126.73 ms` (CPU) |
| **Predicted Center Latitude** | $15.7005^\circ\text{N}$ |
| **Predicted Center Longitude** | $86.7729^\circ\text{E}$ |
| **Displacement Delta ($\Delta\text{lat}, \Delta\text{lon}$)** | $+0.3005^\circ, +0.4729^\circ$ |
| **Confidence Score** | `0.0` (Honest uncalibrated flag) |
| **Provenance Tag** | `MODEL_PREDICTED_ANCHORED` |

---

## 10. CHECKPOINT IMMUTABILITY

All neural network model checkpoint weights remained byte-level identical throughout this phase:

| Checkpoint File | Current SHA256 Hash | Baseline Verification |
| :--- | :--- | :--- |
| `backend/models/center_detector/best.pt` | `56d075e2d255e0d08c53b241b2313bce99d29aa9f6b8c556b835eb3a646c9667` | **UNMODIFIED** |
| `backend/models/center_detector/best_candidate.pt` | `4498a7e76e05b2428bae717d0ef6349323d13183d03e54118c4d40e0c2f3da18` | **UNMODIFIED** |
| `backend/models/center_detector/anchored_best_candidate.pt` | `19876f9f6a4c510fd0ba01bfc5265ad7f9bb02487a0eddcd99865d39565eabbd` | **UNMODIFIED** |

---

## 11. REGRESSION & UNIT TEST RESULTS

- **Test Suite**: `backend/tests/test_real_mosdac_parser.py`
- **Results**: **20 passed, 0 failed** in 14.07s
- **Existing Adapter Tests**: `backend/tests/test_satellite_adapter.py` $\rightarrow$ **9 passed, 0 failed** in 6.56s

---

## 12. SCIENTIFIC LIMITATIONS & DOMAIN SHIFT

1. **Training Dataset Shift**: The center detector model was trained on historical multi-spectral cyclone patches (`data/Cyclone_Images.h5`), which used different sensor platforms, preprocessing scaling, and observed PMW channels.
2. **PMW Imputation**: Zero-filling Channel 3 satisfies the tensor shape contract but removes microwave-derived eyewall signals.
3. **No Accuracy Benchmark Claim**: Successful real-file tensor ingestion and inference verifies interface compatibility and architectural stability; it does **not** constitute a formal scientific validation of prediction accuracy on live INSAT-3DS data.
4. **Uncalibrated Confidence**: The confidence output remains `0.0` because the neural network confidence score is uncalibrated.
5. **Geographic Prior Dependency**: Center estimation depends strictly on an external verified anchor coordinate provided by official database observations.

---

## FINAL STATUS

**REAL MOSDAC PARSER STATUS: PASS — REAL DATA INFERENCE VERIFIED**
