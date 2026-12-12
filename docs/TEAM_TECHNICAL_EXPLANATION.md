# SatQuery AI — Team Module Ownership & Technical Interaction Guide (`docs/TEAM_TECHNICAL_EXPLANATION.md`)

This guide breaks SatQuery AI into clear engineering modules so every team member can trace how data flows across the system and confidently defend their subsystem during technical interviews or jury review.

---

## 1. End-to-End Architecture Summary

SatQuery AI exposes **two complementary interfaces** sharing the same deterministic geospatial engine and SQLite persistence layer:
1. **`/` — Mission Control (`backend/app/mission_control.py` -> `POST /api/v1/analyze`)**: Conversational multi-tool geospatial workspace with historical Sentinel-1/Sentinel-2 search, `Load Both Scenes` live COG fetching, interactive before/after swipe, Leaflet map view, and Mission PDF report download.
2. **`/workbench` — Evidence Workbench v2 (`backend/app/workbench_ui.py` -> `POST /api/v2/investigate`)**: Scientific **Evidence-First Verification Workspace** displaying all 7 Evaluator Panels (Provenance & Quality Gate, Interactive Dual/Swipe Map + GeoJSON Polygons, Verification Checks `C1–C7`, Measurement Formula Panel, Region Evidence Explorer, 9-Step Execution Trace DAG, and Scientific Dossier PDF Export).

---

## 2. Subsystem Ownership Breakdown

| Subsystem | Core Files & Key Symbols | Primary Responsibilities | Interfaces With |
|---|---|---|---|
| **1. Satellite Data Ingestion & Live Providers** | `backend/app/providers/stac_client.py` (`CopernicusSTACClient`)<br>`open_cog_client.py` (`OpenCOGClient`)<br>`process_client.py` (`CopernicusProcessClient`) | Querying CDSE STAC (`2014+` S1, `2015+` S2), unauthenticated Element 84 Earth Search S2 L2A 4-band COG HTTP Range decoding, Planetary Computer S1 RTC (`Predictor=3`) decoding, and chronological `T1 < T2` pair caching. | `backend/app/services/copernicus_service.py`, `backend/app/evidence/pipeline.py` |
| **2. Remote-Sensing Signal Engine** | `backend/app/processing/raster_loader.py`<br>`alignment.py` (`estimate_registration_shift`)<br>`cloud_mask.py` (`compute_joint_cloud_mask`)<br>`indices.py` (`compute_spectral_indices`)<br>`change_detection.py` (`detect_surface_changes`) | Normalized reflectance `[0,1]` loading, 2D FFT phase correlation registration, joint cloud masking, physical `NDVI/NDWI` (and honest RGB proxy fallback), `Δ` differencing, and MMU `>=9 px` noise filtering. | `backend/app/tools/change_tool.py`, `backend/app/evidence/pipeline.py` |
| **3. Evidence-First Verification & Ledger Engine (v2)** | `backend/app/evidence/provenance.py`<br>`quality_gate.py`<br>`change_verifier.py` (`C1–C7`)<br>`measurement.py`<br>`uncertainty.py`<br>`ledger.py` (`extract_region_evidence_patches`) | Enforces SHA-256 checksums, GeoTIFF CRS/resolution checks (blocking unreferenced hectares), 7 change falsification tests including Sentinel-1 SAR `Δσ0` corroboration, itemized `0–100` Evidence Strength Index, and Claim-to-Evidence Ledger generation. | `backend/app/evidence/pipeline.py` (`run_evidence_investigation`), `/api/v2/investigate` |
| **4. Conversational Agent & Tools (`v1`) + Neural Adapter** | `backend/app/agent/controller.py` (`AgenticController`)<br>`registry.py`, `backend/app/tools/*.py`<br>`models/adaptation/adapter.py` (`MultimodalRSAdapter`) | Deterministic keyword + modality routing across 7 tools (`input_validator`, `remote_sensing_vqa`, `scene_caption`, `text_guided_grounding`, `temporal_change`, `optical_sar_fusion`, `mission_report_tool`) plus auxiliary PyTorch Dual-Stream CORINE-19 adapter. | `POST /api/v1/analyze`, `ledger.py` (auxiliary `model_predictions` slot) |
| **5. API Layer, Persistence, Security & Scientific PDF** | `backend/app/main.py`, `validators.py`<br>`services/db_service.py` (`DatabaseService`)<br>`services/trace_service.py`<br>`utils/report_generator.py` | FastAPI validation & rate limiting, security headers, SQLite `WAL` persistence of traces/jobs, and ReportLab PDF generation (`/api/v1/reports/{id}/pdf` and `/api/v2/investigations/{id}/report/pdf`). | Frontend `/` & `/workbench`, local SQLite `data/traces.db` |
| **6. Validation & Automated Testing** | `scripts/validate_evidence_pipeline.py`<br>`tests/test_evidence_pipeline.py`<br>`tests/test_*.py` | Held-out spatial evaluation (`Precision`, `Recall`, `F1`, `IoU`), adversarial ablation (FFT shift trap, `1.22×` illumination drift, PNG block), and full `pytest` regression suite. | All backend modules & API routes |

---

## 3. Team Contribution Matrix Template

*(Fill in actual contributor names next to their verified code ownership before hackathon submission — never assign unverified work.)*

| Contributor Name | Role / Subsystem Owned | Primary Files Modified / Maintained | Live Demo Responsibility |
|---|---|---|---|
| *(Member 1)* | **Backend & Provider Engineering** | `main.py`, `stac_client.py`, `open_cog_client.py`, `process_client.py`, `db_service.py` | Explain FastAPI flow, CDSE + Earth Search COG ingestion, SQLite `WAL` traces |
| *(Member 2)* | **Remote Sensing & Verification Physics** | `indices.py`, `alignment.py`, `cloud_mask.py`, `change_detection.py`, `change_verifier.py`, `measurement.py` | Explain `NDVI/NDWI`, FFT registration, SAR `Δσ0` math, `C1–C7` falsification |
| *(Member 3)* | **Evidence Ledger, Validation & AI/ML** | `provenance.py`, `quality_gate.py`, `uncertainty.py`, `ledger.py`, `adapter.py`, `validate_evidence_pipeline.py` | Walk through Claim-to-Evidence Ledger, held-out F1/IoU metrics, adversarial ablation |
| *(Member 4)* | **Frontend Evaluators UI & Reporting** | `workbench_ui.py`, `mission_control.py`, `report_generator.py` | Operate `/` and `/workbench` live, inspect patches, export & explain Scientific PDF |

---

## 4. What Every Team Member Must Understand Before Q&A
1. **Why two pipelines (`v1` & `v2`) exist:** We preserved backward-compatible `/api/v1/*` Mission Control workflows while introducing the structured 10-stage `/api/v2/investigate` Evidence Workbench so judges can inspect both conversational queries and formal forensic verification.
2. **Why Evidence Strength is NOT a calibrated probability:** Say clearly: *"It is a deterministic `0–100` index across 5 transparent components; `is_calibrated_probability = False`."*
3. **Why real GeoTIFFs matter over screenshots:** Only GeoTIFF tags give verified CRS + pixel scale (`e.g., 27.10m × 25.91m`) and 16-bit NIR (`B08`). Our Quality Gate blocks hectare reporting on consumer PNG/JPEG uploads rather than fabricating measurements.
