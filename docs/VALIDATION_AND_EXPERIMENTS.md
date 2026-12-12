# SatQuery AI v2 — Scientific Validation & Experiments (`docs/VALIDATION_AND_EXPERIMENTS.md`)

> **Core Principle:** Never invent accuracy scores, fabricate benchmark metrics, claim 100% accuracy unless genuinely supported, or pass synthetic-data experiments off as real-world satellite performance. All numbers reported below come directly from executing reproducible verification scripts against files inside this repository.

---

## 1. Validation Objectives

To defend every analytical claim in SatQuery AI against strict scientific and hackathon scrutiny (*"How do you know this is true?"*), validation is split into **two independent layers**:

1. **Real-Data Spatial Split Evaluation (`scripts/validate_evidence_pipeline.py`)**: Evaluates real multi-sensor ESA Sentinel-2 L2A and Sentinel-1A RTC imagery over the Vijayawada / Krishna River basin on a **spatially disjoint held-out test quadrant**, preventing spatial tuning leakage.
2. **Adversarial False-Change & Error-Rejection Ablation (`scripts/validate_evidence_pipeline.py` & `tests/test_evidence_pipeline.py`)**: Tests whether the 7-check Evidence Verifier and Quality Gate successfully reject common remote-sensing failure modes (misregistration edge rings, multiplicative illumination drift, unreferenced PNG area claims) rather than hallucinating flooded hectares.

---

## 2. Dataset Description & Spatial Leakage Prevention

| Property | Value |
|---|---|
| **Location / AOI** | Vijayawada & Prakasam Barrage Corridor, Krishna River Basin, Andhra Pradesh, India (`[80.58, 16.45, 80.71, 16.57]` WGS84) |
| **T1 Pre-Event Optical** | ESA Sentinel-2B L2A (`S2B_44QMD_20240618_0_L2A`, acquired `2024-06-18`, bands `B02/B03/B04/B08`, `512 × 512 × 4 uint16`, scaled `[0, 10000]`) |
| **T2 Post-Event Optical** | ESA Sentinel-2A L2A (`S2A_44QMD_20241001_0_L2A`, acquired `2024-10-01`, bands `B02/B03/B04/B08`, `512 × 512 × 4 uint16`) |
| **Sentinel-1 Pre-Flood SAR** | ESA Sentinel-1A IW GRD RTC (`S1A_IW_GRDH_1SDV_20240820T003107_055289_06BD9B`, acquired `2024-08-20`, bands `VV, VH`, `512 × 512 × 2`) |
| **Sentinel-1 Peak-Flood SAR** | ESA Sentinel-1A IW GRD RTC (`S1A_IW_GRDH_1SDV_20240901T003107_055464_06C415`, acquired `2024-09-01`, bands `VV, VH`, `512 × 512 × 2`) |
| **Held-Out Test Split** | Bottom half of the scene (`rows 256:512, cols 0:512` = `256 × 512` = `131,072` pixels), spatially disjoint from the upper half (`rows 0:256`) used during inspection/tuning. |
| **Metric Pixel Footprint** | `27.10 m × 25.91 m = 702.16 m²/px` (`0.070216 ha/px`) computed from the WGS84 GeoTIFF bounding box over the `512 × 512` grid. |

### Reference Mask Construction (Cross-Sensor Agreement Baseline)
Because an independent pixel-by-pixel manual field survey polygon shapefile for Vijayawada 2024 is not bundled in this repository, `scripts/validate_evidence_pipeline.py` constructs a **cross-sensor reference target** on the held-out `rows 256:512` quadrant requiring **joint multi-sensor agreement**:
- Pre-event optical dry baseline: `NDWI(T1) < 0.0`
- Post-event optical water signature: `NDWI(T2) > 0.12`
- Post-event Sentinel-1 C-band specular water backscatter: `σ0(SAR_post) < -12.5 dB`

On `rows 256:512`, this reference contains **`9,516` pixels (`668.18 ha`)**.

> [!IMPORTANT]
> **Scientific Honesty Disclosure:** Because the reference mask is derived from joint optical-NIR + SAR backscatter thresholds rather than an external government cadastral flood polygon or public labelled dataset (e.g., Sen1Floods11 hand-labelled validation chips), these scores measure **consistency against a multi-sensor physical flood signature on a held-out quadrant**, not ground-surveyed field validation accuracy.

---

## 3. Quantitative Comparison Against Baselines

Command executed: `C:\Python314\python.exe scripts/validate_evidence_pipeline.py` (output artifact: `outputs/validation_real_flood.json`).

### 3.1 Pixel-Level Metrics on Held-Out Quadrant (`131,072` pixels; Reference = `9,516 px / 668.18 ha`)

| Method | TP | FP | FN | TN | Precision | Recall | F1-Score | IoU | Predicted Area |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **RGB-Only Heuristic** (no NIR, uint8) | 974 | 2,508 | 8,542 | 119,048 | 0.2797 | 0.1024 | 0.1499 | 0.0810 | 244.49 ha |
| **Raw Unfiltered ΔNDWI** (`ΔNDWI > 0.10`, no MMU/cloud mask) | 9,516 | 9,410 | 0 | 112,146 | 0.5028 | 1.0000 | 0.6692 | 0.5028 | — |
| **Proposed Multi-Band NIR + Cloud Mask + MMU (>=9 px)** | 8,185 | 6,113 | 1,331 | 115,443 | **0.5725** | 0.8601 | **0.6874** | **0.5237** | 1,003.95 ha |

### 3.2 Key Scientific Observations from Measured Results
1. **Why NIR (`B08`) is Essential Over Visible RGB:** An ordinary 3-band RGB comparison (`rgb_only_heuristic`) misses **89.76% of the inundated water pixels** (Recall `0.1024`, F1 `0.1499`, IoU `0.0810`) and severely underestimates inundated area (`244.49 ha` vs `668.18 ha`) because sediment-laden floodwater in the Krishna basin appears brown/tan in visible channels rather than pure blue.
2. **Why MMU Filtering & Cloud Masking Improve Reliability:** Compared to raw unfiltered `ΔNDWI` (Precision `0.5028`, `9,410` false positives), adding joint cloud masking and 9-pixel Minimum Mapping Unit (MMU) morphological filtering cuts false positives by **35.0%** (`9,410` -> `6,113`), increasing Precision (`0.5028` -> `0.5725`), F1 (`0.6692` -> `0.6874`), and IoU (`0.5028` -> `0.5237`).
3. **Why Predicted Area (`1,003.95 ha`) Exceeds Reference (`668.18 ha`):** The optical-only `detect_surface_changes` step captures wet soil, cloud-shadow fringes, and post-monsoon river shoreline expansion (`S2A 2024-10-01`) where `σ0(2024-09-01)` had not yet peaked or already receded between `Sept 1` and `Oct 1`, resulting in `6,113` optical-only false positives relative to the strict `σ0 < -12.5 dB` mask.

---

## 4. Adversarial False-Change & Guardrail Ablation

To prove the verification ledger does not hallucinate confirmed changes under common failure traps, four controlled tests were executed through `run_evidence_investigation(...)`:

| Adversarial Test Case | Condition Tested | Rule-Based Verdict | SAR Status | Evidence Strength | Area Reported? | Key Measured Outcome |
|---|---|---|---|---:|---|---|
| **Real 2024 Flood + SAR** (`S2` 2024-06-18 vs 2024-10-01 + `S1` pre/post) | Genuine multi-sensor flood | `Verified change candidate` | `CORROBORATED` | `99.9 / 100` | **Yes** (`4,135.45 ha` total scene) | Optical `ΔNDWI` corroborated by S1 backscatter shift |
| **Misregistration Trap (`dx=4, dy=3 px`)** | Same `T1` image shifted (`np.roll`) | `No supported change detected` | `NOT_AVAILABLE_SINGLE_SENSOR` | `62.0 / 100` | Scene check passed | FFT detected `(-4.0, -3.0)` px shift and auto-corrected before differencing (`C1` cleanly rejected edge rings) |
| **Multiplicative Illumination Drift (`1.22×`)** | Same `T1` scaled radiometrically (`×1.22`, distinct date) | `Inconclusive observation` | `NOT_AVAILABLE_SINGLE_SENSOR` | `79.0 / 100` | Guarded | Check `C4` flagged illumination scaling (`1` warning: uniform luminance `r >= 0.96` with `ΔNDVI/ΔNDWI ≈ 0`) |
| **Unreferenced RGB PNG Upload** | Consumer 3-band `.png` without CRS or GSD | `Inconclusive observation` | `NOT_AVAILABLE_SINGLE_SENSOR` | `72.7 / 100` | **Blocked (`False`)** | `blocked_reason`: `"No reliable geospatial resolution or CRS metadata in input image."` |

---

## 5. Auxiliary Neural Model & Legacy Benchmark Transparency

| Artifact | What It Actually Is | Verified Scope & Limitation |
|---|---|---|
| `backend/app/models/adaptation/bigearthnet_adapter.pt` (`1,377,893` bytes) | PyTorch Dual-Stream 2D CNN (`MultimodalRSAdapter`, 19 CORINE classes) | Trained for `20` epochs (`AdamW`, `BCEWithLogitsLoss + InfoNCE`) on `scripts/prepare_bigearthnet_adaptation.py` **synthetic local manifest (`15` 128×128 patches across `train/val/test`)**, NOT the external 464K-patch BigEarthNet archive. Strictly separated in `ledger.py` under `model_predictions` with explicit disclosure; **never used** for physical area or change verdicts. |
| `scripts/evaluate_benchmarks.py` / `run_benchmarks.py` | VQA / Caption / Grounding / Synthetic change harness | Evaluates rule-based/auxiliary templates on local synthetic benchmark suites (`RSVQA-LR/HR`, `RSICD`, `DIOR-RSVG`, `OSCD` manifests). Not presented as real-world flood accuracy. |

---

## 6. Reproducible Manual & Automated Validation Protocol

1. **Automated Unit & Pipeline Tests:**
   ```powershell
   C:\Python314\python.exe -m pytest tests/ -v --tb=short
   ```
2. **Scientific Holdout & Adversarial Suite:**
   ```powershell
   C:\Python314\python.exe scripts/validate_evidence_pipeline.py
   ```
3. **Recommended Production-Grade Next Validation Step (Not Yet Bundled):**
   Evaluate `detect_surface_changes` + `verify_change_evidence` against external manually digitized benchmark polygons from **Sen1Floods11** (Bolivian/Indian hand-labelled Sentinel-1 + Sentinel-2 flood chips) and **Copernicus Emergency Management Service (EMS)** flood delineation vectors, replacing threshold-derived reference masks with independent analyst vectors.
