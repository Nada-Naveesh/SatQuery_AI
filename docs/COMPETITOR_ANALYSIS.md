# Competitor & Platform Analysis — SatQuery AI

**Scope:** Source-level and documentation-level evaluation of 6 open-source GitHub competitors, 4 academic/commercial Earth Observation platforms, and 3 primary satellite data platforms.  
**Verification Standard:** Every claim below reflects direct inspection of public GitHub repository trees/source files, official documentation, or cited search sources. Where internal source code or private benchmarks could not be inspected (e.g., closed commercial platforms), unverified capabilities are explicitly marked.

---

## 1. GitHub Competitors

### 1.1 `Rajdeepbiswas1/SatQueryAI`
- **Problem Statement:** Multimodal remote-sensing assistant built for SIH26167 supporting single-image VQA, text-guided grounding, cross-modal Sentinel-1/Sentinel-2 VQA, and bi-temporal temporal-change VQA behind an agentic query-routing layer.
- **Verified Repo Structure:** `agent/` (`dofa_extractor.py`, `single_image_vqa_router.py`, `cross_modal_vqa_router.py`, `temporal_agent_service.py`, `temporal_change_vqa_tool.py`), `backend/` (`analyze_endpoint.py`, `evidence_renderer.py`, `upload_preprocessor.py`, `temporal_inference_service.py`), `preprocessing/`, `training/`.
- **Architecture & Models:** Modular Python agent + FastAPI backend with DOFA feature extractor (`dofa_extractor.py`) and custom VQA/grounding/temporal V3 model endpoints, plus an `evidence_renderer.py`.
- **Strengths:** Strong ML research focus on DOFA multimodal embeddings, dedicated binary/MCQ VQA routers, and extensive smoke test scripts across single, cross-modal, and temporal paths.
- **Limitations / Unverified Areas:** Centered on VQA/MCQ answering and visual rendering; README and top-level directory show no GeoTIFF CRS/pixel-scale area verification engine, no cloud/misregistration/seasonal false-change rejection pipeline, and no structured claim-to-evidence ledger separating measurements from model predictions (internal model weights/evaluation metrics outside repo are unverified).

### 1.2 `sakshamengineer/AERIS`
- **Problem Statement:** Agentic Vision-Language Assistant for satellite imagery supporting VQA, captioning, change detection, change VQA, and optical+SAR fusion.
- **Verified Repo Structure & Source Inspection:** `Backend/agent/` (`controller.py`, `router.py`, `registry.py`, `compatibility.py`, `evidence.py`, `modality.py`), `Backend/preprocessing/` (`loader.py`, `normalisation.py`, `optical_sar_preprocessor.py`, `validation.py`), `Frontend/` (React + Vite), Qwen2.5-VL + LoRA/PEFT support.
- **Evidence Mechanism (Verified in `Backend/agent/evidence.py`):** `create_evidence()` checks `os.path.exists(path)` and returns `{type, path, description, exists}` — i.e., **file-path existence pointers** to input images and generated change maps, rather than quantitative pixel/index/physics provenance.
- **Validation (Verified in `Backend/agent/compatibility.py`):** Checks image counts (`1` for VQA/captioning, `2` for change detection, `4` for optical+SAR T1/T2 pairs), unreadable files, and pair dimensions. Explicitly notes it does not infer optical vs SAR from extension alone.
- **Strengths:** Clean separation of validation, compatibility, modality routing, and React/Vite frontend; strict 4-image requirement for optical+SAR bi-temporal analysis.
- **Limitations:** Evidence objects are file-existence wrappers without SHA-256 scene provenance, spatial-scale area calculations, cloud/alignment false-change falsification checks, or uncertainty decomposition.

### 1.3 `Aditya-dxt/UrbanChange-AI`
- **Problem Statement:** Explainable geospatial intelligence platform to detect, classify, explain, and investigate urban/peri-urban physical changes from Sentinel-2 imagery.
- **Verified Repo Structure & Source Inspection:** Multi-service Docker Compose architecture: `/backend` (FastAPI orchestrator, PostGIS database, 144 passing tests documented in README), `/satellite` (Sentinel-2 STAC search, cloud filtering, windowed COG streaming), `/ml` (Siamese U-Net with Attention), `/gis` (projected UTM CRS $m^2$ area calculations, sensitive-zone spatial intersections/buffering), `/intelligence` (`models/`, `services/`), `/shared` (JSON schemas), `/frontend` (React 18).
- **Important Self-Disclosure (Verified in README):** Explicitly discloses `"Yes, mock data is used... Machine Learning service operates in high-fidelity mock adapter mode (ML_ADAPTER=mock), and GIS provides clearly-labeled sample sensitive layers"`.
- **Strengths:** Strongest GIS engineering among the hackathon repos — separates UTM CRS area calculation and sensitive-zone intersection in `/gis`, uses PostGIS, streams windowed COGs in `/satellite`, and maintains honest mock-mode disclosure.
- **Limitations:** In the published demo configuration, `/ml` defaults to mock adapter mode (`ML_ADAPTER=mock`); focused on urban change + GIS zoning intersection rather than multi-sensor SAR corroboration or falsification checks against seasonal phenology/misregistration.

### 1.4 `devkev2k6/satquery-ai`
- **Problem Statement:** Multimodal satellite intelligence & cross-modal radar fusion agent (SIH26167) with VQA, grounding, bi-temporal change, and Optical+SAR fusion.
- **Verified Repo Structure:** `frontend/app.py` (Streamlit), `agent/` (`controller.py`, `input_validator.py`, `task_classifier.py`), `backend/` (`captioning_tool.py`, `change_detection_tool.py`, `fusion_tool.py`, `grounding_tool.py`, `vqa_tool.py`), HuggingFace / PEFT LoRA references.
- **Strengths:** Clean 6-tier conceptual layering (UI + PDF brief -> agent controller -> 5 specialist tools), Streamlit deployability (`vercel.json` / HF Spaces config).
- **Limitations:** Follows the standard SIH26167 chatbot/tool-router + spectral heuristic overlay pattern; no COG live archive streaming, no multi-check false-change verification gate, and no claim-to-evidence ledger inspected in `agent/` or `backend/`.

### 1.5 `IPT-MMDA/dt4lc` (Digital Twin for Land Cover)
- **Problem Statement:** Cognitive digital twin framework for land-cover change detection and vegetation analysis using Sentinel-2, Landsat, or custom imagery with plain-language LLM orchestration (JOSS paper + Zenodo DOI + AGPL-3.0).
- **Verified Repo Structure & Docs:** `dta/` (`config/`, `dti/`, `registry.yaml`), `server/`, `cognitive_ui/`, `tests/`, `paper.md`, CI workflows.
- **Algorithms & Data:** Built-in deterministic pipelines (NDVI, EVI, NDWI, NDSI, snow/land-cover classification, Prithvi reconstruction, Delineate-Anything field boundaries, custom band math, bi-temporal `km²` stats and map swipe). LLMs (Ollama/OpenAI/Anthropic/Mistral) plan execution graphs without running raw pixel math.
- **Strengths:** Production scientific rigor, CI/CD, JOSS peer-reviewed publication, real multi-spectral band math, explicit separation of LLM planner vs deterministic raster analyses.
- **Limitations:** Designed as an open-ended geospatial digital-twin workbench (often requiring GEE/external keys for cloud data) rather than a forensic verification system that tests whether a detected change is an artifact of misregistration/clouds/seasonality or builds a cryptographic claim-to-evidence audit ledger.

### 1.6 `Bireswar-Sett/Akasha`
- **Problem Statement:** Modular agentic Earth Observation platform combining a Qwen2.5-7B-Instruct controller with hosted specialist VLMs (`GeoChat`, `TEOChat`, `M²CD`) plus FastAPI, Firebase Auth/Storage, and React/Vite frontend.
- **Verified Repo Structure:** `agent/` (`app.py`, `qwen/controller`), `backend/`, `frontend/`, `models/`, `docker-compose.yml`.
- **Strengths:** True multi-step agent loop with cloud auth/storage security (short-lived signed URLs) and clean decoupling between LLM controller and specialist VLM microservices.
- **Limitations:** Relies on heavy GPU-hosted VLM specialist endpoints (`GeoChat`, `TEOChat`, `M²CD`) that do not natively enforce pixel-level physical index verification, CRS-guarded area math, or deterministic false-change elimination rules.

---

## 2. Academic & Commercial Earth Observation Platforms

| Platform | Problem Statement & Architecture | Data Sources | Models & Change Methodology | Explainability / Validation | Key Limitation vs Evidence-First Need |
|---|---|---|---|---|---|
| **GeoChat** (`mbzuai-oryx.github.io/GeoChat/`) | Grounded RS VLM built on LLaVA-1.5 (CLIP ViT-L/14-336 + MLP + Vicuna-7B + LoRA) trained on 318k GeoChat-Instruct pairs | RGB aerial/satellite benchmarks | Single-image VQA, captioning, region dialogue, text-coordinate grounding | Evaluated on RS benchmarks (AID, UC Merced, RSVQA, DIOR) | Single-image only (no native bi-temporal change), RGB-only (blind to NIR/SWIR/SAR), text-token bbox coordinates risk hallucination |
| **TerraQ** (`terraq.di.uoa.gr`) | Spatiotemporal QA engine (NKUA / ESA DA4DTE) translating natural language into satellite archive queries | Copernicus / EO spatiotemporal catalogs | NL-to-structured query translation (replacing manual SPARQL/filters) | Focused on query accuracy & archive retrieval | Primarily catalog/spatiotemporal QA rather than pixel-level bi-temporal falsification & area verification |
| **GeoNova** (`geonova.ai`) | Commercial/ESA-BIC GeoAI platform turning satellite feeds into geospatial embeddings & business insights | Copernicus & multi-sensor EO streams | Geospatial foundation embeddings (conceptually analogous to AlphaEarth/Clay) | Commercial SLA/product outputs (internal model code & validation closed/unverified) | Closed commercial black box; internal verification rules & raw proofs cannot be audited by users |
| **AID.earth / LLMgeoChat** (`aid-earth.com`) | Conversational GeoAI wrapping Google Earth Engine + RAG over user vectors/docs | Google Earth Engine + user AOIs | LLM generates GEE execution plans for NDVI/biomass/deforestation/UHI | Map outputs & charts from GEE computations | Requires GEE cloud setup/project; focuses on generating analytics rather than automated false-change audit & offline verifiable ledgers |

---

## 3. Satellite Data Platforms (Phase 5 Reference Summary)

1. **Copernicus Data Space Ecosystem (CDSE — `dataspace.copernicus.eu`):**
   - Provides free open Copernicus Sentinel-1 GRD (from 2014) and Sentinel-2 L2A (from 2015) under open Copernicus licensing (with mandatory attribution).
   - **APIs & Limits:** Public STAC/RESTO catalog search (unauthenticated); Sentinel Hub Process API (~50,000 requests/month free tier, OAuth2 required), openEO (~10,000 credits/month), OData/S3 (12 TB / 30-day rolling window, max 4 concurrent connections).
   - **Open COG Alternative (`open_cog_client.py`):** Public AWS/Element 84 `sentinel-cogs` (`sentinel-2-l2a`) and Microsoft Planetary Computer (`sentinel-2-l2a`, `sentinel-1-rtc`) provide raw 10m uint16 reflectance and RTC SAR COGs via HTTP Range requests **without requiring CDSE credentials**.
2. **Google Earth Engine (`earthengine.google.com`):**
   - Cloud planetary computation engine (`earthengine-api` + REST). Free strictly for **noncommercial academic/research/nonprofit** use inside a registered Google Cloud Project (EECU quotas); requires user authentication and commercial licensing for fee-for-service use. Not suitable as a zero-auth offline-portable hackathon dependency.
3. **NASA Worldview / GIBS (`worldview.earthdata.nasa.gov`):**
   - Open-access WMTS/WMS/XYZ pre-rendered **visualization tile** service (MODIS, VIIRS, etc.). Great for visual reference/basemaps, **NOT valid as raw scientific multi-band reflectance data** (tiles are pre-stretched RGB/visual renders). Raw science products live in NASA Earthdata / LP DAAC (requiring Earthdata Login).

---

## 4. Capability Comparison Matrix

| Capability | GitHub Competitors (`SatQueryAI`, `AERIS`, `UrbanChange-AI`, `dt4lc`, `Akasha`) | Our Current `SatQuery-AI` | Proposed Evidence-First Upgrade |
|---|---|---|---|
| **NL Query Routing & VQA** | All 6 implement LLM or rule-based routing + VQA/grounding/overlays | Deterministic `AgenticController` + 7 specialist tools | Preserve & expose explicit intent + execution trace |
| **Real Multi-Band EO Data** | `dt4lc` (GEE/Sentinel), `UrbanChange-AI` (`satellite/` COG stream), others mostly upload/VLM | `open_cog_client.py` streams real 4-band S2 & 2-band S1 COGs, **but `load_image_from_bytes` drops B08 NIR & local AP catalog uses PIL-drawn images** | Fix 4-band preservation end-to-end; ship **real cached Sentinel-2 + Sentinel-1 GeoTIFF demo pairs** clearly separated from synthetic data |
| **Data Provenance Ledger** | Minimal metadata (`AERIS` file paths; `UrbanChange` metadata schema) | Basic `InputSummary` + SHA-256 `trace_id` JSON; missing scene/checksum provenance | Full `DataProvenanceRecord` per scene (provider, mission, product ID, datetime, level, cloud %, CRS, GSD, bands, source, SHA-256) |
| **Pre-Analysis Quality Gate** | `AERIS` dimension/count check; `dt4lc` cloud filter; `UrbanChange` cloud/CRS check | `InputValidatorTool` checks dims & dates; `check_spatial_compatibility` checks CRS/bbox | Unified **6-check Quality Gate** (`dims, bands, GSD, CRS, dates, cloud/nodata, FFT alignment shift, georef`) -> `SUITABLE / WARNINGS / UNSUITABLE` |
| **Alignment & Co-Registration Check** | Resizing / rasterio reprojection (`dt4lc`, `satellite/`) | `align_scenes()` uses PIL Bilinear resize **without shift detection** | **FFT Phase Correlation** estimating $(\Delta x, \Delta y)$ pixel shift + peak correlation + false-edge risk flag + shift correction |
| **False-Change Verification Pipeline** | **Missing across all 6 hackathon repos** (raw model/index diffs presented directly as change) | **Missing** (`change_detection.py` outputs raw thresholded ΔNDVI/ΔNDWI directly) | **7-Check Verification Engine**: magnitude, spatial contiguity, cloud-edge proximity, global illumination/seasonal shift, misregistration edge-ring test, optional Sentinel-1 SAR corroboration -> ruled verdict (`Verified change candidate` / `Probable` / `Inconclusive` / `No supported change`) |
| **Claim-to-Evidence Ledger** | **Missing** (`AERIS` returns file paths; `UrbanChange` has GIS overlap summary) | **Missing** (returns flat `metric_summary` + text answer) | Structured **Claim-to-Evidence Ledger** strictly separating `Source Observations`, `Calculated Measurements`, `Model Predictions`, and `AI Explanations` |
| **Measurement Verification** | `UrbanChange-AI` UTM $m^2$ in `/gis`; `dt4lc` $\text{km}^2$ stats | `statistics.py` multiplies by default `10.0m` **even for unreferenced PNGs** | `MeasurementVerificationEngine`: pixel count × pixel area $m^2$ -> $\text{ha}$ with explicit formula + **strictly blocks hectares when unreferenced** |
| **Uncertainty / Evidence Strength** | Model softmax/heuristic confidence or none | Uncalibrated linear sum (`0.25*Qv + ...`) called `"Confidence %"` | Transparent **Evidence Strength Score (0–100)** with itemized factor breakdown (explicitly not called calibrated probability) |
| **Scientific Validation** | Mostly self-reported or mock (`UrbanChange-AI` `ML_ADAPTER=mock`) | `evaluate_benchmarks.py` reports `100%` on 128×128 solid synthetic patches | Reproducible pixel/polygon evaluation on **real Sentinel-2 scenes** with confusion matrix, Precision, Recall, F1, IoU, and honest limitations |

---

## 5. What Must We Avoid Copying?

Across the surveyed hackathon and research landscape, the following features are **already commoditized** and provide zero defensible differentiation on their own:
1. **Ordinary Satellite VQA / Image Captioning Chatbots:** Passing an image + question to a VLM or rule template and printing a paragraph.
2. **Simple Natural-Language Tool Routing:** Classifying a query into `{VQA, Caption, Grounding, Change}` — every SIH26167 team (`SatQueryAI`, `AERIS`, `devkev2k6`, `Akasha`) already does this.
3. **Raw Difference Overlays Without Falsification:** Coloring $|\text{T2} - \text{T1}|$ or $\Delta\text{NDWI}$ in red/blue on a map and calling it "flooded/urban change" without testing whether clouds, shadows, seasonal greening, or 2-pixel misregistration caused it.
4. **Fake "Confidence: 94%" Badges:** Multiplying arbitrary weights or classifier logits and presenting them to users as scientific certainty.
5. **Visual Tiles / Mock Data Masquerading as Satellite Analytics:** Using pre-rendered RGB tiles or drawn images while reporting `"10m Sentinel-2 hectares"`.

**Our Defensible Open Opportunity:** **Evidence-First Satellite Intelligence** — shifting the core product from *"What does the image look like?"* to *"Can this change claim be independently verified, exactly how was every square meter measured, what alternative explanations were ruled out, and what cryptographic & physical evidence supports it?"*
