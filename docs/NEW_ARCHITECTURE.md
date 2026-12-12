# New Architecture & Opportunity Proposal — Evidence-First Satellite Intelligence (SatQuery AI v2)

---

## 1. Defensible Open Opportunity: Evidence-First Satellite Intelligence

### Reframing the Core Question
Existing remote-sensing AI tools (including our v1 baseline, `Rajdeepbiswas1/SatQueryAI`, `sakshamengineer/AERIS`, `devkev2k6/satquery-ai`, `Bireswar-Sett/Akasha`, and `GeoChat`) optimize for:
> *"What does the satellite image show?"*

For high-stakes disaster response, urban enforcement, or technical hackathon evaluation, the question evaluators actually ask is:
> *"Can this observation be independently verified, how was every square meter calculated, what alternative explanations (clouds, seasonality, misregistration) were ruled out, and what cryptographic & physical evidence proves it?"*

### Recommended New Feature: End-to-End Verification & Claim-to-Evidence Ledger Pipeline
We upgrade SatQuery AI from a query-routed VQA/overlay dashboard into a **Verification-First Scientific Investigation Workbench** anchored on six deterministic, auditable layers:
1. **Data Provenance Manager (`backend/app/evidence/provenance.py`)**: Records verifiable metadata per scene (provider, mission, sensor, product ID, acquisition date/time, processing level, cloud %, CRS, resolution, bands, retrieval source, SHA-256 digest) — never inventing missing fields.
2. **Satellite Data Quality Gate (`backend/app/evidence/quality_gate.py`)**: Evaluates image dimensions, bands, spatial resolution compatibility, CRS consistency, date ordering, missing/nodata ratios, cloud/shadow contamination, and FFT phase-correlation co-registration shift before running detection, returning `SUITABLE`, `SUITABLE_WITH_WARNINGS`, or `UNSUITABLE`.
3. **Sub-Pixel Co-Registration & Alignment Verification (`backend/app/processing/alignment.py`)**: Adds 2D FFT Phase Correlation (`estimate_registration_shift`) to quantify $(\Delta x, \Delta y)$ misregistration and flag/mitigate false edge-ring changes.
4. **7-Check Evidence-Based Change Verification Engine (`backend/app/evidence/change_verifier.py`)**: Investigates each change claim through 7 explicit, reproducible rules:
   - Check 1: Spectral/backscatter signal above calibrated noise floor.
   - Check 2: Spatial contiguity (connected-component ratio vs scattered speckle).
   - Check 3: Cloud & shadow edge proximity test (detects false change hugging cloud boundaries).
   - Check 4: Global seasonal / illumination shift test (distinguishes uniform phenology/brightness shifts from localized structural/water transitions).
   - Check 5: Misregistration edge-ring test (detects boundary-only halos caused by spatial shift).
   - Check 6: **Independent Second-Sensor Corroboration** (when co-registered Sentinel-1 C-band SAR is available, tests whether optical water expansion matches SAR specular backscatter attenuation $\Delta \sigma^0_{\text{VV}} < -2.0\text{ dB}$; explicitly states `"Not independently corroborated"` when SAR is absent).
   - Check 7: Spectral/physical consistency (true NIR/SWIR vs uncalibrated RGB proxy warning).
   - Assigns an explicit rule-based verdict: `Verified change candidate`, `Probable change`, `Inconclusive observation`, or `No supported change detected`.
5. **Measurement Verification Engine (`backend/app/evidence/measurement.py`)**: Exposes pixel count, pixel resolution, area/pixel ($m^2$), total area ($m^2$ and $\text{ha}$), explicit step-by-step formula string, CRS/geodesic method, and assumptions — **strictly blocking hectare outputs for unreferenced imagery**.
6. **Transparent Evidence-Strength Assessor & Claim-to-Evidence Ledger (`uncertainty.py`, `ledger.py`)**:
   - Replaces pseudo-probability `"Confidence %"` with an itemized **Evidence Strength Score (0–100)** showing every deduction and contribution (explicitly documented as a deterministic evidence index, not a calibrated probability).
   - Emits a structured **Claim-to-Evidence Ledger** strictly separating **Source Observations**, **Calculated Measurements**, **Model Predictions**, and **AI Explanations**, persisted with SHA-256 hashes in SQLite (`data/satquery.db`) and `outputs/{trace_id}/evidence_ledger.json`.

---

## 2. Competitive Differentiation Summary

- **Why It Is Different:** Instead of treating an overlay or file path (`AERIS`) as proof, or assuming synthetic patches prove real accuracy (`evaluate_benchmarks.py` v1), every claim in SatQuery v2 links to an auditable ledger containing exact pixel formulas, 7 explicit verification pass/fail checks, misregistration shift $(\Delta x, \Delta y)$, alternative explanations, and optional independent Sentinel-1 SAR corroboration.
- **What Competitors Already Do:** Natural-language intent routing (`SatQueryAI`, `AERIS`, `devkev2k6`, `Akasha`), basic spectral index differences (`dt4lc`), UTM polygon area & GIS overlays (`UrbanChange-AI`), and VLM captioning (`GeoChat`).
- **What Is Genuinely Missing in Published Competitor Repos:**
  1. Systematic falsification checks ruling out clouds, seasonal illumination shifts, and sub-pixel misregistration before announcing change.
  2. Strict separation of **Measured Satellite Quantities** vs **Model Predictions** vs **AI Explanations**.
  3. Cross-sensor optical + Sentinel-1 SAR corroboration tied directly to a claim ledger (honestly reporting when absent).
  4. Honest blocking of unreferenced area calculations and replacement of RGB heuristics with explicit proxy warnings.

---

## 3. Selected Flagship Demonstration Use Case (Phase 4)

### **Flood & Inundation Verification Over Vijayawada / Krishna River Basin (Real Sentinel-2 Optical + Sentinel-1 SAR Cross-Sensor Corroboration)**
- **Real-World Event:** Historic Vijayawada / Budameru / Krishna River floods (late August – September 2024) & multi-year Vijayawada corridor monitoring (2019–2025).
- **Why This Scenario Wins:**
  1. **Genuine Public Satellite Data:** Verified ESA Sentinel-2 L2A 4-band (`B02, B03, B04, B08`, 10m GSD, tile `44QMD`) and ESA Sentinel-1 GRD/RTC C-band SAR (`VV, VH`, 10m GSD) archived in `data/copernicus_cache/` via Element 84 Earth Search & Microsoft Planetary Computer (no API keys required, fully offline-reproducible).
  2. **All-Weather Physics Justification:** Demonstrates why optical-only flood detection struggles during monsoon cloud cover, and how Sentinel-1 SAR specular attenuation ($\sigma^0_{\text{VV}}$ drop) independently corroborates water inundation.
  3. **Clear Validation & Impact:** Water boundaries around Prakasam Barrage / Krishna River channels & inundated floodplains are visually unambiguous, measurable in hectares with exact 10m GSD pixel math ($1\text{ px} = 100\text{ m}^2 = 0.01\text{ ha}$), and verifiable against independently labeled flood reference polygons.

---

## 4. Target Modular Architecture

```text
User / Evaluator Dashboard (Interactive Scientific Investigation Workspace)
   ├── Data Overview & Provenance Inspector (Mission, Sensor, Dates, CRS, GSD, SHA-256)
   ├── Interactive Map & Split/Swipe Overlay + AOI Selector + Polygon Inspector
   ├── Verification Panel (Verdict, 7 Pass/Fail Checks, Alternative Explanations)
   ├── Measurement Panel (Pixel Count, Resolution, Formula Breakdown, Uncertainty)
   ├── Evidence Explorer (Select Claim/Region -> T1/T2 Patches, Diff, Indices/SAR, Ledger)
   ├── Execution Trace Viewer (Step-by-step Pipeline DAG with timings & I/O)
   └── Scientific Report Exporter (ReportLab PDF compiled from actual ledger)
          │
          ▼  (REST /api/v2/investigate, /api/v2/demo-investigations, /api/v2/report/pdf)
FastAPI Backend Gateway (Preserves /api/v1/* & /api/*)
   ├── 1. Ingestion & Multi-Band GeoTIFF Decoder (fixes 4-band NIR & 2-band SAR TIFF bugs)
   ├── 2. DataProvenanceManager (SHA-256 + genuine TIFF/STAC metadata only)
   ├── 3. SatelliteQualityGate (Dims, Bands, CRS, GSD, Dates, Cloud/Nodata, Georef)
   ├── 4. Geospatial Preprocessing (FFT Phase-Correlation Co-Registration + Cloud Mask + Indices)
   ├── 5. Bi-Temporal Change Engine & Spatial Region Extractor (GeoJSON in CRS + Pixel)
   ├── 6. ChangeVerificationEngine (7 Falsification & SAR Corroboration Checks)
   ├── 7. MeasurementVerificationEngine (Georef-guarded m² / ha + explicit formula)
   ├── 8. EvidenceStrengthAssessor (Itemized 0–100 score + drivers)
   ├── 9. ClaimToEvidenceLedger (Source Obs vs Calc Measurements vs Predictions vs AI Text)
   └── 10. Persistent Store (SQLite WAL + outputs/{trace_id}/evidence_ledger.json + PDF)
```

---

## 5. Required Data, Algorithms, Files, Difficulty & Validation Plan

- **Required Data:** Cached genuine Sentinel-2 L2A 4-band (`B02,B03,B04,B08`) & Sentinel-1 SAR (`VV,VH`) GeoTIFFs over Vijayawada (`[80.58, 16.45, 80.71, 16.57]`), plus live Open COG streaming (`open_cog_client.py`) and optional CDSE OAuth Process API. Synthetic data is moved to clearly marked test/synthetic utilities only.
- **Required Algorithms:**
  - Normalized Difference Water Index $\text{NDWI} = (B03 - B08) / (B03 + B08)$, $\text{NDVI} = (B08 - B04) / (B08 + B04)$, $\Delta\text{NDWI}$, $\Delta\text{NDVI}$.
  - 2D FFT Phase Correlation for sub-pixel shift $(\Delta x, \Delta y)$ estimation.
  - SAR logarithmic backscatter conversion $\sigma^0_{\text{dB}} = 10 \log_{10}(I)$ and cross-date $\Delta\sigma^0_{\text{dB}}$ flood drop verification.
  - Morphological Minimum Mapping Unit filtering & connected-component polygon extraction (`scipy.ndimage`).
- **Required Source Files (New + Updated):**
  - Fix existing bugs in `backend/app/utils/image_io.py`, `backend/app/providers/process_client.py`, `backend/app/processing/indices.py`, `backend/app/processing/alignment.py`, `backend/app/tools/change_tool.py`, `backend/app/tools/grounding_tool.py`, `backend/app/utils/report_generator.py`, `backend/app/main.py`.
  - Add `backend/app/evidence/` (`__init__.py`, `schemas.py`, `provenance.py`, `quality_gate.py`, `change_verifier.py`, `measurement.py`, `uncertainty.py`, `ledger.py`, `pipeline.py`).
  - Upgrade UI in `backend/app/mission_control.py` with a dedicated **Scientific Investigation Workspace** (or integrated tabs exposing all 7 evaluator panels cleanly).
  - Add validation script `scripts/validate_real_flood.py` + comprehensive `tests/test_evidence_pipeline.py`.
- **Development Difficulty:** Medium-High (requires fixing real multi-band/GeoTIFF decoding pitfalls cleanly without breaking existing 123 tests, while implementing deterministic physics/verification math and wiring all 7 evaluator UI panels to real backend state).
- **Validation Strategy:**
  - Evaluate real Sentinel-2 + Sentinel-1 scenes against independently verified water/flood reference masks/polygons derived from higher-contrast/manual-audited reference grids (avoiding spatial leakage and never reporting synthetic 100% benchmarks as real satellite accuracy).
  - Compute pixel-level Precision, Recall, F1, IoU, Confusion Matrix, and area error vs reference polygons, plus ablation of false-change rejection on shifted/cloudy pairs.
- **Risks & Fallback Plan:**
  - *Risk 1:* External network down during live demo. *Mitigation:* Pre-cached verified real Sentinel-2 & Sentinel-1 GeoTIFFs packaged locally in `backend/demo_data/vijayawada_flood_verified/` for instant zero-network execution.
  - *Risk 2:* Breaking existing `/api/v1/*` contracts. *Mitigation:* Keep existing `/api/v1/*` schemas/endpoints backward-compatible while adding `/api/v2/*` investigation endpoints and fixing underlying multi-band GeoTIFF bugs carefully.
