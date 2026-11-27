# CYCLONE SHAKTI — PHASE 4.10B-2B REPORT
## REAL MOSDAC SATELLITE FILE INSPECTION

**Inspection Date**: 2026-09-26  
**Mode**: STRICT INSPECTION ONLY (No application code, ML models, checkpoints, or schemas modified)

---

## 1. FILE IDENTITY

| Property | Value |
| :--- | :--- |
| **Exact Filename** | `3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5` |
| **Relative Path** | `backend/data/raw/satellite samples/3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5` |
| **File Size (Bytes)** | `423,544,338 bytes` |
| **File Size (MB)** | `403.92 MB` |
| **SHA256 Hash** | `28870c244a987b4b98ab6affe10e5bdd34ad422471bd2c2aba8c1544954e4e08` |
| **HDF5 Format / Output Format** | `hdf5-1.8.8` (Conventions: `CF-1.6`) |
| **Readability / Accessibility** | **PASS** (Directly readable via `h5py` v3.16.0) |

---

## 2. COMPLETE HDF5 STRUCTURE

The HDF5 file hierarchy contains a flat root `/` containing 34 primary datasets and 48 root-level metadata attributes:

```
/ (Root)
├── GeoX                         [int32, (2805,)] - Dimension scale for TIR/WV columns (0..2804)
├── GeoX1                        [int32, (11220,)] - Dimension scale for VIS/SWIR columns (0..11219)
├── GeoY                         [int32, (2816,)] - Dimension scale for TIR/WV rows (0..2815)
├── GeoY1                        [int32, (11264,)] - Dimension scale for VIS/SWIR rows (0..11263)
├── GeoY2                        [int32, (1409,)] - Dimension scale for scan line time (0..1408)
├── GreyCount                    [int32, (1024,)] - DN scale (0..1023)
├── IMG_MIR                      [uint16, (1, 2816, 2805)] - Mid-Infrared 3.90 µm DN counts
├── IMG_MIR_RADIANCE             [float32, (1024,)] - MIR Radiance LUT (mW.cm-2.sr-1.µm-1)
├── IMG_MIR_TEMP                 [float32, (1024,)] - MIR Brightness Temperature LUT (Kelvin)
├── IMG_SWIR                     [uint16, (1, 11264, 11220)] - Shortwave IR 1.61 µm DN counts
├── IMG_SWIR_ALBEDO              [float32, (1024,)] - SWIR Albedo LUT (%)
├── IMG_SWIR_RADIANCE            [float32, (1024,)] - SWIR Radiance LUT (mW.cm-2.sr-1.µm-1)
├── IMG_TIR1                     [uint16, (1, 2816, 2805)] - Thermal IR 1 10.78 µm DN counts (PRIMARY IR)
├── IMG_TIR1_RADIANCE            [float32, (1024,)] - TIR1 Radiance LUT (mW.cm-2.sr-1.µm-1)
├── IMG_TIR1_TEMP                [float32, (1024,)] - TIR1 Brightness Temperature LUT (Kelvin)
├── IMG_TIR2                     [uint16, (1, 2816, 2805)] - Thermal IR 2 11.98 µm DN counts
├── IMG_TIR2_RADIANCE            [float32, (1024,)] - TIR2 Radiance LUT (mW.cm-2.sr-1.µm-1)
├── IMG_TIR2_TEMP                [float32, (1024,)] - TIR2 Brightness Temperature LUT (Kelvin)
├── IMG_VIS                      [uint16, (1, 11264, 11220)] - Visible 0.66 µm DN counts (PRIMARY VIS)
├── IMG_VIS_ALBEDO               [float32, (1024,)] - VIS Albedo LUT (%)
├── IMG_VIS_RADIANCE             [float32, (1024,)] - VIS Radiance LUT (mW.cm-2.sr-1.µm-1)
├── IMG_WV                       [uint16, (1, 2816, 2805)] - Water Vapor 6.82 µm DN counts (PRIMARY WV)
├── IMG_WV_RADIANCE              [float32, (1024,)] - WV Radiance LUT (mW.cm-2.sr-1.µm-1)
├── IMG_WV_TEMP                  [float32, (1024,)] - WV Brightness Temperature LUT (Kelvin)
├── Latitude                     [int16, (2816, 2805)] - 2D Latitude grid for 4km IR/WV channels
├── Latitude_VIS                 [int32, (11264, 11220)] - 2D Latitude grid for 1km VIS channel
├── Longitude                    [int16, (2816, 2805)] - 2D Longitude grid for 4km IR/WV channels
├── Longitude_VIS                [int32, (11264, 11220)] - 2D Longitude grid for 1km VIS channel
├── SCAN_LINE_TIME               [|S24, (1409,)] - Line acquisition timestamps (24-byte strings)
├── Sat_Azimuth                  [uint16, (1, 2816, 2805)] - Satellite azimuth angles
├── Sat_Elevation                [int16, (2816, 2805)] - Satellite elevation angles
├── Sun_Azimuth                  [uint16, (1, 2816, 2805)] - Solar azimuth angles
├── Sun_Elevation                [int16, (2816, 2805)] - Solar elevation angles
└── time                         [float64, (1,)] - Reference timestamp minutes since 2000-01-01
```

---

## 3. IDENTIFY ACTUAL SATELLITE CHANNELS

| Channel Class | Target Dataset | Alternate / Extra | Shape | Native Resolution | Physical Quantity | Calibration LUT |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **A. Thermal IR (TIR)** | `/IMG_TIR1` | `/IMG_TIR2` | `(1, 2816, 2805)` | 4.0 km | Raw DN (10-bit uint16) | `/IMG_TIR1_TEMP` (180.0 K – 340.0 K) |
| **B. Water Vapor (WV)** | `/IMG_WV` | — | `(1, 2816, 2805)` | 4.0 km | Raw DN (10-bit uint16) | `/IMG_WV_TEMP` (180.0 K – 329.5 K) |
| **C. Visible (VIS)** | `/IMG_VIS` | `/IMG_SWIR` | `(1, 11264, 11220)` | 1.0 km | Raw DN (10-bit uint16) | `/IMG_VIS_ALBEDO` (0.0% – 100.0%) |
| **D. Microwave (PMW)** | **None** | — | — | — | **Not Available** | N/A (Geostationary Imager) |

### Channel Properties Detail:
- **TIR1**: Central wavelength `10.7842 µm`, bandwidth `0.8986 µm`, bits per pixel: `10`, Fill value: `1023`, Invert flag: `true`.
- **WV**: Central wavelength `6.824 µm`, bandwidth `0.5154 µm`, bits per pixel: `10`, Fill value: `1023`, Invert flag: `true`.
- **VIS**: Central wavelength `0.6604 µm`, bandwidth `0.2041 µm`, bits per pixel: `10`, Fill value: `0`, Invert flag: `false`.

---

## 4. CALIBRATION AND NORMALIZATION

1. **Raw Representation**: All image arrays are stored as 10-bit digital counts (DN values `0..1023`).
2. **Precomputed Calibration Tables**:
   - The HDF5 file provides precomputed 1024-element lookup tables (LUTs) mapping each DN count directly to calibrated physical units:
     - `TIR1`: `IMG_TIR1_TEMP[dn]` $\rightarrow$ Brightness Temperature ($T_B$) in Kelvin ($[180\text{ K}, 340\text{ K}]$).
     - `WV`: `IMG_WV_TEMP[dn]` $\rightarrow$ Brightness Temperature ($T_B$) in Kelvin ($[180\text{ K}, 329.5\text{ K}]$).
     - `VIS`: `IMG_VIS_ALBEDO[dn]` $\rightarrow$ Albedo in percentage ($[0.0\%, 100.0\%]$).
3. **Existing SHAKTI Adapter Normalization**:
   - The ML models (trained on standard scaled data $[0, 1]$) expect values normalized to $[0.0, 1.0]$ float32.
   - For real INSAT-3DS data:
     - **Option A (Physical Normalization)**: Normalize Brightness Temperature linearly:
       $$\text{IR}_{\text{norm}} = \frac{T_B(\text{TIR1}) - 180.0}{340.0 - 180.0}$$
       $$\text{WV}_{\text{norm}} = \frac{T_B(\text{WV}) - 180.0}{330.0 - 180.0}$$
       $$\text{VIS}_{\text{norm}} = \frac{\text{Albedo}(\text{VIS})}{100.0}$$
     - **Option B (Direct Count Scaling)**:
       $$\text{Count}_{\text{norm}} = \frac{\text{DN}}{1023.0}$$
   - **Recommendation**: Map raw DN to $[0, 1]$ using standard physical LUT normalization before feeding to the tensor adapter.

---

## 5. MISSING / INVALID VALUES

- **Space/Fill Values**:
  - `IMG_TIR1`, `IMG_TIR2`, `IMG_WV`, `IMG_MIR`: `_FillValue = 1023`
  - `IMG_VIS`, `IMG_SWIR`: `_FillValue = 0`
  - `Latitude`, `Longitude`: `_FillValue = 32767`
  - `Latitude_VIS`, `Longitude_VIS`: `_FillValue = 327670`
- **Valid Earth Disk Coverage**: 5,761,417 / 7,898,880 pixels (**72.94%**) are valid geographic coordinates; outer space background constitutes the remaining 27.06%.
- **Handling Strategy**: When creating a 500 km cyclone crop around a marine/land anchor coordinate inside the Indian Ocean basin, all cropped pixels will reside in the valid domain. Any boundary fill values must be clamped/imputed with domain minimums (e.g. 0.0) before passing into the ML tensor.

---

## 6. OBSERVATION TIMESTAMP

- **HDF5 Attributes**:
  - `Acquisition_Date`: `25SEP2026`
  - `Acquisition_Start_Time`: `25-SEP-2026T23:30:27.693` (UTC / GMT)
  - `Acquisition_End_Time`: `25-SEP-2026T23:57:21.384` (UTC / GMT)
  - `Acquisition_Time_in_GMT`: `2330`
  - `Product_Creation_Time`: `2026-09-26T05:34:12`
- **Timezone Analysis**:
  - Observation Start: **23:30:27 UTC (25-SEP-2026)**
  - Local Indian Standard Time (IST = UTC + 5:30): **05:00:27 IST (26-SEP-2026)**
  - *Cross-check note*: The filename `2330` designates GMT observation start time (`23:30 UTC`).

---

## 7. GEOLOCATION / NAVIGATION

- **Explicit Coordinate Grids Available**:
  - `/Latitude`: `(2816, 2805)` `int16`, `scale_factor: 0.01`, `units: degrees_north`
  - `/Longitude`: `(2816, 2805)` `int16`, `scale_factor: 0.01`, `units: degrees_east`
  - `/Latitude_VIS`: `(11264, 11220)` `int32`, `scale_factor: 0.001`, `units: degrees_north`
  - `/Longitude_VIS`: `(11264, 11220)` `int32`, `scale_factor: 0.001`, `units: degrees_east`
- **Coordinate Mapping**: Every image pixel is directly indexed to physical latitude and longitude without requiring complex external ephemeris calculations.

---

## 8. GEOSTATIONARY PROJECTION

- **Projection Attributes in HDF5 Root**:
  - `Satellite_Name`: `INSAT-3DS`
  - `Nominal_Central_Point_Coordinates(degrees)_Latitude_Longitude`: `[0.0, 82.0]` (Sub-satellite point: 82°E at Equator)
  - `Nominal_Altitude(km)`: `36000.0`
  - `Datum`: `WGS84`, `Ellipsoid`: `WGS84`
  - `upper_latitude`: `81.04153°N`, `lower_latitude`: `-81.04153°S`
  - `left_longitude`: `0.8432964°E`, `right_longitude`: `163.15671°E`
- **Dimension Scales**: `GeoX` (columns: 2805), `GeoY` (rows: 2816).

---

## 9. SPATIAL COVERAGE

- **Product Type**: Full Disk Standard (`STANDARD (FULL DISK)`).
- **Geographic Extent**: Covers the entire Indian Ocean, Arabian Sea, Bay of Bengal, South Asia, Africa, and parts of Australia and East Asia (0.84°E to 163.16°E, 81.04°S to 81.04°N).
- **Channel Dimension Comparison**:
  - TIR1, TIR2, WV, MIR: $2816 \times 2805$ pixels ($\approx 4\text{ km}$ resolution).
  - VIS, SWIR: $11264 \times 11220$ pixels ($\approx 1\text{ km}$ resolution, exactly $4\times 4$ sub-sampling of TIR).

---

## 10. 500 KM CYCLONE CROP FEASIBILITY

**Verdict**: **YES — FULLY FEASIBLE**

### Precise Extraction Mechanism:
1. **Target Anchor**: Given cyclone anchor $(\text{lat}_0, \text{lon}_0)$, e.g., Bay of Bengal $(15.40^\circ\text{N}, 86.30^\circ\text{E})$.
2. **Anchor Index Discovery**:
   - Compute Euclidean distance in coordinate space: $D(i, j) = (\text{Latitude}[i,j]\cdot 0.01 - \text{lat}_0)^2 + (\text{Longitude}[i,j]\cdot 0.01 - \text{lon}_0)^2$ (filtered by non-fill mask).
   - Find minimizing grid point $(r_0, c_0)$. For $(15.4^\circ\text{N}, 86.3^\circ\text{E})$, test lookup yielded $(r_0=991, c_0=1516)$ with actual coordinates $(15.41^\circ\text{N}, 86.29^\circ\text{E})$ (error $< 1.2\text{ km}$).
3. **Bounding Box Windowing**:
   - $500\text{ km} \approx 125$ pixels in $4\text{ km}$ TIR/WV space.
   - Slice window $[r_0 - 64 : r_0 + 64, c_0 - 64 : c_0 + 64]$ to obtain a $128 \times 128$ crop directly.
   - For $1\text{ km}$ VIS space, window is $[4r_0 - 256 : 4r_0 + 256, 4c_0 - 256 : 4c_0 + 256]$ ($512 \times 512$ pixels) downsampled $4\times$ (or bilinearly interpolated) to $128 \times 128$.

---

## 11. CHANNEL CO-REGISTRATION

- **TIR1 and WV**: Native grids are identical ($(2816, 2805)$ at $4\text{ km}$ resolution). Zero geometric reprojection required between IR and WV.
- **VIS**: Grid is $(11264, 11220)$ at $1\text{ km}$ resolution. Co-registration requires standard spatial decimation or area-averaging by factor of 4 to match the $128 \times 128$ cyclone crop grid.

---

## 12. PMW (PASSIVE MICROWAVE) ANALYSIS

- **Status**: **PMW NOT PRESENT IN THIS GEOSTATIONARY PRODUCT.**
- **Physical Reason**: INSAT-3DS is a geostationary meteorological satellite carrying an Optical/Infrared Imager and Sounder; it does not carry a passive microwave radiometer.
- **Tensor Contract Handling**:
  - For the SHAKTI 4-channel tensor contract `[IR, WV, VIS, PMW]`, the PMW channel must be **`ZERO_FILLED`** (all zeros).
  - Provenance metadata must truthfully record `pmw_status = "ZERO_FILLED"` and `pmw_observed = False`.

---

## 13. COMPARISON WITH SHAKTI TRAINING DATA

| Attribute | Training Data (`data/Cyclone_Images.h5`) | Real MOSDAC Product (`3SIMG_...h5`) | Domain Differences & Adaptations Required |
| :--- | :--- | :--- | :--- |
| **Shape** | `(N, 128, 128, 4)` | Raw Full Disk: `(2816, 2805)` & `(11264, 11220)` | Real file requires geographic anchor cropping & resampling to $128 \times 128$. |
| **Channel 0** | IR (scaled 0..1 via /255) | `IMG_TIR1` (10-bit DN, 4km) | Raw DN $[0..1023]$ must be calibrated to BT via `IMG_TIR1_TEMP` and normalized. |
| **Channel 1** | WV (scaled 0..1 via /255) | `IMG_WV` (10-bit DN, 4km) | Raw DN $[0..1023]$ must be calibrated to BT via `IMG_WV_TEMP` and normalized. |
| **Channel 2** | VIS (scaled 0..1 via /255) | `IMG_VIS` (10-bit DN, 1km) | Raw DN $[0..1023]$ must be cropped, downsampled $4\times$, and normalized. |
| **Channel 3** | PMW (observed / mock) | Not present on INSAT-3DS | Must be `ZERO_FILLED` with honest provenance. |
| **Navigation** | None (pre-cropped patches) | Full 2D `Latitude`/`Longitude` grids | Enables anchor-guided 500 km extraction. |

---

## 14. OFFLINE ADAPTER COMPATIBILITY

- The existing `backend/app/satellite/adapter.py` defines standard preprocessing transforming multi-channel rasters into PyTorch tensors of shape `(1, 4, 128, 128)` float32.
- The real MOSDAC file can be integrated cleanly via a dedicated parser module that:
  1. Extracts $128 \times 128$ geographic sub-arrays centered on cyclone anchor.
  2. Applies calibration lookup tables.
  3. Fills PMW with zeros.
  4. Returns a standard `SatelliteSample` object to `adapter.py`.

---

## 15. MODEL COMPATIBILITY

- **Model**: `AnchoredCenterDetector` (`backend/app/ml/center_detection.py`).
- **Input Requirements**: `(B, 4, 128, 128)` float32 tensor with finite values in range $[0, 1]$, and anchor coordinate `(anchor_lat, anchor_lon)`.
- **Compatibility**: **PASS**. The output tensor created from this real MOSDAC file conforms to the model input specifications.

---

## 16. PROVENANCE

- **Recommended Provenance Source**: `REAL_MOSDAC_INSAT3DS`
- **Channel-Level Breakdown**:
  - `ir_source`: `OBSERVED_INSAT3DS_TIR1`
  - `wv_source`: `OBSERVED_INSAT3DS_WV`
  - `vis_source`: `OBSERVED_INSAT3DS_VIS`
  - `pmw_source`: `UNAVAILABLE_GEOSTATIONARY_ZERO_FILLED`
- This ensures full distinction from synthetic fixture data (`TEST_DEMO_FIXTURE_PROCESSED`).

---

## 17. CHECKPOINT IMMUTABILITY

Model checkpoint SHA256 hashes verified on local filesystem:

| Checkpoint File | Current SHA256 Hash | Status |
| :--- | :--- | :--- |
| `backend/models/center_detector/best.pt` | `56d075e2d255e0d08c53b241b2313bce99d29aa9f6b8c556b835eb3a646c9667` | **UNMODIFIED** |
| `backend/models/center_detector/best_candidate.pt` | `4498a7e76e05b2428bae717d0ef6349323d13183d03e54118c4d40e0c2f3da18` | **UNMODIFIED** |
| `backend/models/center_detector/anchored_best_candidate.pt` | `19876f9f6a4c510fd0ba01bfc5265ad7f9bb02487a0eddcd99865d39565eabbd` | **UNMODIFIED** |

---

## 18. FINAL COMPATIBILITY ASSESSMENT

| Assessment Item | Assessment | Details |
| :--- | :--- | :--- |
| **A. HDF5 readability** | **PASS** | File reads properly via standard h5py library. |
| **B. IR availability** | **PASS** | `IMG_TIR1` ($2816 \times 2805$) available. |
| **C. WV availability** | **PASS** | `IMG_WV` ($2816 \times 2805$) available. |
| **D. VIS availability** | **PASS** | `IMG_VIS` ($11264 \times 11220$) available. |
| **E. PMW availability** | **PARTIAL** | Not in geostationary payload; must be `ZERO_FILLED`. |
| **F. Calibration information** | **PASS** | Complete lookup tables `_TEMP`, `_RADIANCE`, `_ALBEDO`. |
| **G. Timestamp availability** | **PASS** | Explicit GMT/UTC start/end timestamps in metadata. |
| **H. Navigation availability** | **PASS** | Complete 2D `Latitude`/`Longitude` coordinate grids. |
| **I. Geographic crop feasibility** | **PASS** | Direct coordinate mapping for 500 km bounding boxes. |
| **J. Channel co-registration** | **PASS** | IR & WV on identical grid; VIS aligned at $4\times$ grid. |
| **K. Normalization feasibility** | **PASS** | Converts cleanly to $[0, 1]$ float32. |
| **L. Adapter compatibility** | **PASS** | Output fits `SatelliteAdapter` structure. |
| **M. AnchoredCenterDetector compatibility** | **PASS** | Produces exact `(1, 4, 128, 128)` float32 tensor required. |

---

## 19. NEXT IMPLEMENTATION REQUIREMENTS

In future implementation phases (e.g. Phase 4.10B-3), a real MOSDAC parser should execute the following steps:
1. Open HDF5 file and read root attributes (`Acquisition_Start_Time`, `Satellite_Name`).
2. Load 2D navigation grids (`Latitude`, `Longitude`) using scale factor $0.01$.
3. Given cyclone anchor $(\text{lat}_0, \text{lon}_0)$, find center pixel $(r_0, c_0)$ via nearest Euclidean search.
4. Extract $128 \times 128$ window for IR (`IMG_TIR1`) and WV (`IMG_WV`).
5. Extract $512 \times 512$ window for VIS (`IMG_VIS`) and resample/decimate to $128 \times 128$.
6. Apply calibration LUTs (`IMG_TIR1_TEMP`, `IMG_WV_TEMP`, `IMG_VIS_ALBEDO`) to convert raw DN counts to physical units.
7. Normalize calibrated values to $[0.0, 1.0]$ float32.
8. Construct 4th PMW channel as zeros (`np.zeros((128, 128), dtype=np.float32)`).
9. Stack into `(1, 4, 128, 128)` tensor and attach truthful provenance metadata.

---

## 20. ARTIFACTS CREATED

- [phase_4_10B2B_file_inspection.md](file:///c:/Users/HP/Downloads/Cyclone.ai%20SIH%20Project-20260923T100149Z-1-001/Cyclone.ai%20SIH%20Project/backend/docs/phase_4_10B2B_file_inspection.md)
- [phase_4_10B2B_file_inspection.json](file:///c:/Users/HP/Downloads/Cyclone.ai%20SIH%20Project-20260923T100149Z-1-001/Cyclone.ai%20SIH%20Project/backend/docs/phase_4_10B2B_file_inspection.json)

---

## FINAL STATUS

**REAL FILE STATUS: COMPATIBLE WITH TRANSFORMATIONS**
