# SatQuery AI — Technical Methodology & Physics Pipeline (`docs/TECHNICAL_METHODOLOGY.md`)

This document explains every mathematical formula, remote-sensing filter, spatial registration step, and neural/deterministic distinction implemented in SatQuery AI (`v1` tools and `v2` Evidence Workbench).

---

## 1. End-to-End Deterministic Signal Processing Pipeline (`v2` & Shared Modules)

```mermaid
flowchart LR
  S1["T1 GeoTIFF / Upload"] --> PROV["SHA-256 & Metadata Provenance"]
  S2["T2 GeoTIFF / Upload"] --> PROV
  PROV --> ALIGN["2D FFT Phase Correlation Alignment"]
  ALIGN --> CLOUD["Cloud & No-Data Masking"]
  CLOUD --> QG["Quality Gate (8 Checks)"]
  QG --> SPEC["Spectral Indices (NDVI / NDWI / NDBI)"]
  SPEC --> CHG["Bi-Temporal Differencing & MMU (>=9 px)"]
  SAR["Optional Sentinel-1 Pre/Post SAR"] --> VERIF["7-Check Change Verifier (C1-C7)"]
  CHG --> VERIF
  VERIF --> MEAS["Geospatial Area Engine (Hectares)"]
  VERIF --> UNC["Evidence Strength Index (0-100)"]
  MEAS --> LEDGER["Claim-to-Evidence Ledger + GeoJSON + SHA-256"]
  UNC --> LEDGER
```

---

## 2. Optical Radiometric Indices & Visible RGB Proxies (`backend/app/processing/indices.py`)

Reflectance bands in 16-bit Sentinel-2 Level-2A GeoTIFFs are normalized by surface reflectance scale `10000.0` into `[0.0, 1.0]` inside `raster_loader.py` (`load_raster_scene`). Let `eps = 1e-5`:

### 2.1 True Multispectral Formulas (When Band `B08` NIR Is Present: `has_true_nir = True`)
- **Normalized Difference Vegetation Index (Rouse et al.):**
  $$\text{NDVI} = \frac{B_{08} - B_{04}}{B_{08} + B_{04} + \epsilon}$$
- **Normalized Difference Water Index (McFeeters 1996):**
  $$\text{NDWI} = \frac{B_{03} - B_{08}}{B_{03} + B_{08} + \epsilon}$$
  Open clear/turbid water reflects green (`B03`) more strongly than near-infrared (`B08`), which water strongly absorbs (`NDWI > 0`).
- **Built-Up Indicator (`B11` SWIR vs Fallback Composite):**
  - If true `SWIR` (`B11`) is present: $\text{NDBI} = \frac{B_{11} - B_{08}}{B_{11} + B_{08} + \epsilon}$ (Zha 2003).
  - If only 4 bands `[B02, B03, B04, B08]` are present (standard AWS Earth Search COG mode):
    $$\text{NDBI}_{\text{proxy}} = 0.65 \cdot \frac{B_{04} - B_{08}}{B_{04} + B_{08} + \epsilon} + 0.35 \cdot (\bar{B}_{\text{vis}} - 0.25)$$

### 2.2 Consumer RGB Proxy Mode (When NIR Is Absent: `has_true_nir = False`)
SatQuery AI explicitly marks `is_rgb_proxy = True` and never equates these with physical NDVI/NDWI:
- Vegetation proxy (`VARI`-like): $(\text{G} - \text{R}) / (\text{G} + \text{R} + \epsilon)$
- Water proxy: $(\text{B} - \text{R}) / (\text{B} + \text{R} + \epsilon)$ gated by dark brightness `< 0.38` and blue dominance.

---

## 3. Spatial Grid Co-Registration (`backend/app/processing/alignment.py`)

Before subtracting pixels, `align_scenes` matches raster dimensions and `estimate_registration_shift` computes sub-scene translational misalignment `(dx, dy)` using **2D FFT Phase Correlation**:

1. Zero-mean grayscale arrays $G_1, G_2$ are windowed by a separable 2D Hanning taper $W = w_y \cdot w_x^T$ to suppress border wrap-around.
2. Compute normalized cross-power spectrum:
   $$R(u, v) = \frac{\mathcal{F}(G_1 \odot W) \cdot \mathcal{F}(G_2 \odot W)^*}{\left|\mathcal{F}(G_1 \odot W) \cdot \mathcal{F}(G_2 \odot W)^*\right| + 10^{-8}}$$
3. Inverse FFT yields peak impulse correlation coordinate `(dy, dx)`.
4. If detected shift exceeds `0.5 px` and is `<= 25%` of image dimension (`pipeline.py` / `align_scenes`), `shift_corrected = True` aligns scenes cleanly prior to pixel differencing so building edges do not produce false ring alerts.

---

## 4. Cloud Masking & Change Classification (`cloud_mask.py` & `change_detection.py`)

### 4.1 Joint Cloud & No-Data Validity Mask
A pixel is marked valid (`valid_mask`) **only if it is clear in BOTH T1 and T2** (`compute_joint_cloud_mask`):
- When ESA **SCL** band is available: masks `[0 (NO_DATA), 1 (SATURATED), 3 (CLOUD_SHADOW), 8, 9 (CLOUD), 10 (CIRRUS), 11 (SNOW)]`.
- Spectral fallback (4-band reflectance): masks bright achromatic white clouds (`brightness > 0.88` AND `whiteness > 0.90` AND `blue > 0.80`) or zero-filled borders (`R=G=B=0`).

### 4.2 Bi-Temporal Differencing & Minimum Mapping Unit (MMU) Filtering
Inside `detect_surface_changes` (`change_detection.py`):
- Spectral Euclidean L1 delta: `diff_spectral = mean(|T2 - T1|)` across shared channels; requires `diff_spectral > 0.045`.
- Water increase (`water_increase_mask`): `ΔNDWI > 0.10` with `NDWI(T2) > 0.0` (or `diff_spectral > 0.08` & `NDWI(T2) > 0.04` & `ΔNDWI > 0.04`).
- Water decrease, built-up expansion (`ΔNDBI > 0.08`), vegetation gain (`ΔNDVI > 0.06`), vegetation loss (`ΔNDVI < -0.05`).
- **Minimum Mapping Unit (MMU):** Every class mask passes through connected-component noise filtering removing isolated salt-and-pepper speckle smaller than `min_mapping_unit_pixels = 9` (`~0.09 ha` at 10m GSD or `~0.63 ha` at 26.5m GSD).

---

## 5. Sentinel-1 C-Band SAR Physics & Corroboration (`change_verifier.py`)

In `backend/app/evidence/change_verifier.py` (`_sar_to_sigma0_db`):
- Raw calibrated linear RTC backscatter $\gamma_0$ stored as `uint16` scaled by `10000` (from Planetary Computer / CDSE) converts to logarithmic decibels:
  $$\sigma_0\ (\text{dB}) = 10 \cdot \log_{10}(\max(\gamma_{\text{lin}}, 10^{-5}))$$
- 8-bit grayscale SAR uploads map smoothly across `[-25.0, +5.0]` dB for qualitative consistency checks.
- **Physical Flood Signature:** Smooth open water acts as a specular reflector, bouncing radar waves away from the satellite receiver and dropping backscatter strongly (`σ0 < -13.0 dB` or temporal drop `Δσ0 < -1.0 dB`). Built-up metal/concrete walls cause **dihedral double-bounce**, raising backscatter (`Δσ0 >= +0.8 dB`).

---

## 6. 7-Check Change Falsification Suite (`verify_change_evidence`)

Every candidate investigation passes through **7 explicit deterministic rules** (`C1`–`C7`):

| Check | Name | Rule / Threshold | What Failure Means |
|---|---|---|---|
| **C1** | Signal-to-Noise Significance | Changed valid area `>= 0.08%` and `>= 9` pixels | Difference falls below radiometric noise floor (`-> No supported change detected`) |
| **C2** | Spatial Cluster Cohesion | `>= 1` connected cluster `>= 20 px`; top cluster ratio `>= 45%` | Scattered pixel noise rather than cohesive ground phenomenon |
| **C3** | Cloud & Shadow Edge Exclusion | `< 35%` of change within 4-px cloud halo; cloud `<= 50%` | Cloud/shadow edge bleed mimicking dark floodwater |
| **C4** | Seasonal & Illumination Drift | `FG/BG contrast >= 1.35x`; rejects luminance correlation `r >= 0.96` with `ΔNDVI & ΔNDWI < 0.025` | Multiplicative solar exposure scaling without real land transition |
| **C5** | Misregistration Edge-Ring | Residual shift `<= 3.5 px` & static T1 Sobel-edge overlap `<= 72%` | Hollow change rings caused by sub-scene offset |
| **C6** | Independent SAR Corroboration | Water: `>= 35%` pixels `Δσ0 < -1 dB` (net `<= -1 dB`) OR `>= 55%` post `σ0 < -13 dB` with `<= -2 dB` land contrast | Optical-only observation or weak/conflicting radar evidence |
| **C7** | True Spectral Band Physics | Both scenes carry genuine `B08` NIR | Missing NIR forces warning against RGB proxy confusion |

---

## 7. Geospatial Area Verification (`backend/app/evidence/measurement.py`)

1. Checks `prov2.is_georeferenced`. **If False** (e.g., PNG/JPEG without GeoTIFF CRS & transform), **strictly blocks area calculation** (`area_reported = False`, `total_changed_area_ha = None`).
2. When georeferenced, computes exact pixel width and height in meters via projected scale tags or WGS84 Haversine distance (`compute_pixel_dimensions_meters` in `provenance.py`):
   $$\text{Area}_{\text{px}} (\text{m}^2) = w_{\text{px}} \times h_{\text{px}}, \qquad \text{Area (ha)} = \frac{N_{\text{changed}} \times \text{Area}_{\text{px}}}{10,000}$$

---

## 8. Deterministic Evidence Strength Index (`backend/app/evidence/uncertainty.py`)

Replaces arbitrary "94% confidence" claims with an itemized **`0–100` index** (`is_calibrated_probability = False`):
1. **Atmospheric Clarity (max 20):** `(valid_pct / 100) × 20`
2. **Alignment & Overlap (max 20):** `(overlap / 100) × 10 + max(0, 10 - shift_px × 2)`
3. **Spectral & CRS Fidelity (max 20):** `+12` (true `B08` NIR) + `+8` (verified GeoTIFF CRS/GSD)
4. **Falsification Checks C1–C5 (max 25):** `+5` per `PASS`, `+2` per `WARN`
5. **SAR Cross-Sensor Corroboration (max 15):** `+15` (`CORROBORATED`), `+5` (single-sensor baseline), `+3` (`WEAK_OR_CONFLICTING`)

---

## 9. Auxiliary Neural Adapter (`backend/app/models/adaptation/adapter.py`)

`MultimodalRSAdapter` is a compact dual-stream PyTorch CNN (`optical_stem` 3-ch + `sar_stem` 2-ch -> `256`-d LayerNorm `fusion_gate` -> `19`-class CORINE logits & InfoNCE projection). In `v2`, its output is appended strictly as **auxiliary model context** in `claim_ledger.model_predictions` and **never alters** deterministic spectral area or verification verdicts.
