# SatQuery AI — Complete Live Hackathon Demo Script (`docs/DEMO_SCRIPT.md`)

This script walks through a reliable **3–5 minute live demonstration** covering the primary **Evidence Workbench (`/workbench`)**, **Scientific Validation metrics**, **PDF Dossier export**, and **Historical Copernicus Live Search (`/`)**, using only verified working features in the repository.

---

## 0. Pre-Flight Startup Checklist (Before Stepping Up to Judges)

Run from the repository root (`C:\Users\Nada Naveesh\OneDrive\Desktop\Satquery-AI`):

```powershell
C:\Python314\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Verify port `8000` is free beforehand (`netstat -ano | findstr :8000`). Open two browser tabs ready to present:
1. Primary showcase: **`http://127.0.0.1:8000/workbench`** (Evidence-First Scientific Workbench v2)
2. Historical Discovery & Conversational Mode: **`http://127.0.0.1:8000/`** (Mission Control)

---

## 1. 30-Second Opening Hook

> *"Existing satellite chatbots take an image, ask a vision model to describe it, and output a confident paragraph—even if the image is a shifted copy, a seasonal brightness change, or an uncalibrated screenshot with no scale.*
> *SatQuery AI flips the question from **'What does this picture look like?'** to **'Can this ground change be proved mathematically, with exact satellite provenance, falsification checks, and independent radar corroboration?'***"

---

## 2. Step-by-Step Live Demonstration Sequence (3–4 Minutes)

### Step A — Run the Offline-Guaranteed Verified Multi-Sensor Investigation (`/workbench`)
1. On **`http://127.0.0.1:8000/workbench`**, ensure **`Verified Real Demo`** mode is active.
2. Select **`Vijayawada / Krishna River Flood Verification (2024 S2 + Sentinel-1 SAR)`** (default pre-selected package).
3. Click **`Run Verified Investigation`**.
   - **What happens live:** Executes all 9 stages (`run_evidence_investigation` in `backend/app/evidence/pipeline.py`) over real cached ESA **Sentinel-2B (`2024-06-18`)**, **Sentinel-2A (`2024-10-01`)**, and two **Sentinel-1A C-band RTC (`2024-08-20` vs `2024-09-01`)** GeoTIFFs.

### Step B — Walk Judges Through the 7 Evaluator Panels
1. **Panel 1 — Data Provenance & Quality Gate:**
   - Point out exact scene IDs (`S2B_44QMD_20240618_0_L2A`, `S2A_44QMD_20241001_0_L2A`), `B02/B03/B04/B08 (NIR)`, verified CRS (`EPSG:4326`), `SHA-256` digests, and Quality Gate status **`SUITABLE`**.
2. **Panel 2 — Interactive Map & Swipe / Overlay Viewer:**
   - Toggle between **`Swipe T1/T2`**, **`Detected Overlay`**, and **`Interactive AOI Map`**. Show the red/blue/yellow flood & land-change polygons overlaid cleanly on Vijayawada without visual clutter.
3. **Panel 3 — 7-Check Change Verification (`C1–C7`):**
   - Highlight verdict: **`Verified change candidate`**.
   - Emphasize **Check C5 (Misregistration Edge-Ring)** via 2D FFT phase correlation and **Check C6 (Independent SAR Corroboration: `CORROBORATED`)**, explaining how radar confirmed specular floodwater (`σ0 < -13 dB` / drop `Δσ0 < -1 dB`) independently of optical clouds.
4. **Panel 4 — Geospatial Measurement & Math Transparency:**
   - Show explicit pixel math: Pixel count × `m²/px` ÷ `10,000` = **`4,135.45 ha`** (total changed surface area across the scene), derived strictly from GeoTIFF bounds.
5. **Panel 5 — Evidence Strength Index (`99.9 / 100`):**
   - Point out the explicit honesty banner: **`is_calibrated_probability = False`** — itemized deterministic weights rather than a fabricated neural confidence score.
6. **Panel 6 — Region Evidence Explorer (Interactive Deep-Dive):**
   - Click any region card (e.g., **`REG-01`**). Immediately inspect the cropped **T1 RGB patch**, **T2 RGB patch**, **Spectral L1 Difference heatmap**, **`ΔNDWI / ΔNDVI` delta patch**, polygon GeoJSON, and mean **`Δσ0` SAR backscatter shift**.
7. **Panel 7 — Execution Trace DAG & Scientific PDF Dossier:**
   - Expand the **9-Step Execution Trace** showing per-stage timings and I/O summaries.
   - Click **`Export Scientific Dossier (PDF)`** (`/api/v2/investigations/{trace_id}/report/pdf`) and open the downloaded PDF showing provenance hashes, verification checks, before/after rasters, overlays, and limitations.

### Step C — Show Guardrail Honesty (Quick Proof)
- Mention or click/demonstrate the unreferenced PNG test (or show `scripts/validate_evidence_pipeline.py` output):
  - *"If someone uploads an ordinary `.png` screenshot without GeoTIFF CRS metadata, our Quality Gate refuses to output fake hectares (`area_reported = False: No reliable geospatial resolution or CRS metadata in input image`), and if two identical images are shifted by 4×3 pixels, FFT detects `(-4.0, -3.0)` and outputs `No supported change detected`."*

### Step D — Show Historical Copernicus Search & Open COG Retrieval (`Live Copernicus` or `/`)
1. Switch to **`Live Copernicus`** tab in `/workbench` (or open `/` Mission Control in **`Bi-Temporal Pair`** mode).
2. Enter **`Vijayawada, India`**, select **`2020`** (T1) and **`2024`** (T2), click **`Search`** -> **`Load Both Scenes`**.
3. Show how chronological sorting guarantees **`T1 < T2`** and **`open_cog_client.py`** retrieves genuine 4-band Sentinel-2 GeoTIFF pixels unauthenticated via HTTP Range requests (fallback-protected by local Copernicus cache if hall Wi-Fi drops).

---

## 3. Safe Zero-Network Backup Plan (If Venue Wi-Fi Fails)

- **Do NOT panic:** Switch straight to **`http://127.0.0.1:8000/workbench`**, which defaults to **`Verified Real Demo`** (`vijayawada_flood_2024_verified` and `vijayawada_multiyear_2020_2024_verified`). Both cases use real archived ESA Sentinel-2 + Sentinel-1 GeoTIFFs on local disk (`data/copernicus_cache/process_rasters/`), execute full 9-stage math live in `< 2 seconds`, and generate genuine Scientific PDF Dossiers completely offline.
- Keep `outputs/validation_real_flood.json` open in an editor tab to cite held-out F1 (`0.6874`), IoU (`0.5237`), RGB baseline F1 (`0.1499`), and adversarial ablation verdicts cleanly.
