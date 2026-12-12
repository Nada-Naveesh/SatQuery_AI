# SatQuery AI — Technical Jury Q&A Playbook (`docs/JUDGE_QA.md`)

This playbook contains **42 structured technical Q&As** organized across the exact domains evaluators probe at national hackathons and engineering interviews. Every single answer follows a 5-part defense structure anchored strictly to verified files and measured outputs in this repository.

---

## Section A: Core Concept, Differentiation & Architecture (Q1–Q6)

### Q1. How is SatQuery AI different from an ordinary satellite VQA or AI chatbot?
1. **Simple explanation:** Ordinary AI chatbots look at one satellite picture and guess a confident paragraph. SatQuery AI acts like a forensic investigator: it checks the file's real metadata, runs physics-based math, runs 7 tests to try to *disprove* fake changes, checks radar if available, and gives an evidence ledger showing exactly how it knows.
2. **Technical explanation:** Instead of routing pixels directly into an unconstrained generative captioner, `/workbench` (`POST /api/v2/investigate`) enforces a deterministic 9-stage verification DAG (`Provenance -> FFT Co-registration -> Joint Cloud Mask -> 8-Check Quality Gate -> Spectral Differencing + MMU -> 7-Check Change Falsification -> Geospatial Measurement -> Deterministic Evidence Strength Index -> Tamper-Evident Claim-to-Evidence Ledger`). Narrative text in `ai_explanation` is generated strictly from verified facts and computed quantities rather than inventing numbers.
3. **Actual source file / function:** `backend/app/evidence/pipeline.py` (`run_evidence_investigation`), `backend/app/evidence/ledger.py` (`build_claim_to_evidence_ledger`).
4. **Practical example:** Feeding an ordinary unreferenced PNG to a VQA chatbot yields fabricated area numbers, whereas SatQuery AI outputs `"area_reported": false` with `"No reliable geospatial resolution or CRS metadata in input image"`.
5. **What to demonstrate:** Run the default Vijayawada 2024 Flood demo on `/workbench` and click **Execution Trace** and **Claim-to-Evidence Ledger** to show Source Observations strictly separated from Calculated Measurements and Model Predictions.

### Q2. Why do you expose both `/` (Mission Control) and `/workbench` (Evidence Workbench v2)?
1. **Simple explanation:** Mission Control (`/`) lets users ask natural-language questions across 4 interactive analysis modes and search historical Copernicus archives, while `/workbench` is the dedicated scientific inspection dashboard built for strict verification and forensic region inspection.
2. **Technical explanation:** Backward-compatible `/api/v1/*` routes drive `AgenticController` (`classify_intent`) across 7 specialized modular tools (`input_validator`, `remote_sensing_vqa`, `scene_caption`, `text_guided_grounding`, `temporal_change`, `optical_sar_fusion`, `mission_report_tool`). Both UIs share the same `backend/app/processing/` spectral/alignment/cloud engine, CDSE/Earth Search providers, and SQLite persistence (`traces.db`), while `/api/v2/investigate` layers strict falsification rules (`C1–C7`) and region patch ledgers on top.
3. **Actual source file / function:** `backend/app/main.py` (`/`, `/workbench`, `/api/v1/analyze`, `/api/v2/investigate`), `backend/app/agent/controller.py` (`AgenticController`), `backend/app/mission_control.py`, `backend/app/workbench_ui.py`.
4. **Practical example:** A user discovers 2020 and 2024 Sentinel-2 scenes via `/api/v1/copernicus/historical/compare` on `/workbench` (`Live Copernicus` tab), retrieves multi-band pixels via `POST /api/v1/copernicus/load-pair`, and inspects them through `/api/v2/investigate`.
5. **What to demonstrate:** Click **Evidence Workbench (v2)** from the `/` top bar to jump to `/workbench` and back cleanly.

### Q3. How does `AgenticController` route queries in `/api/v1/analyze`, and can it hallucinate tool choices?
1. **Simple explanation:** It does not rely on an unpredictable LLM to guess which tool to run. It uses clear rules examining how many images you uploaded, their sensor type, and action verbs in your question.
2. **Technical explanation:** `AgenticController.classify_intent` inspects explicit `task_hint` overrides, image count (`image_count == 2`), detected modalities (`"sar"` vs `"optical"`), and explicit keyword lists (`"change"`, `"between"`, `"penetrate"`, `"highlight"`, `"where is"`, `"describe"`), selecting deterministically from `ToolRegistry` without stochastic LLM prompt failures.
3. **Actual source file / function:** `backend/app/agent/controller.py` (`AgenticController.classify_intent`), `backend/app/agent/registry.py`.
4. **Practical example:** Uploading 2 optical dates triggers rule 2 (`"Detected 2 temporal acquisition scenes. Routing to temporal_change_tool"`), whereas uploading 1 optical + 1 SAR image triggers rule 1 (`optical_sar_fusion_tool`).
5. **What to demonstrate:** Run a query on `/` Mission Control and click the **Trace** modal to show `router_reasoning` and exact tool timing records.

### Q4. How does the Claim-to-Evidence Ledger prevent mixing measurements with AI text?
1. **Simple explanation:** Think of it like a court evidence folder: raw sensor IDs go in one pocket, exact math formulas in a second pocket, neural network guesses in a third pocket, and the summary paragraph in the fourth—sealed with a SHA-256 digital fingerprint.
2. **Technical explanation:** `ClaimEvidenceRecord` schema enforces four orthogonal dictionaries/fields: `source_observations`, `calculated_measurements`, `model_predictions`, and `ai_explanation`. A SHA-256 digest (`sha256_evidence_hash`) is computed over canonical sorted JSON of `claim_id`, `claim_statement`, `verdict`, `algorithm_version`, `source_observations`, `calculated_measurements`, and all 7 `verification.checks`.
3. **Actual source file / function:** `backend/app/evidence/schemas.py` (`ClaimEvidenceRecord`), `backend/app/evidence/ledger.py` (`build_claim_to_evidence_ledger`).
4. **Practical example:** On Vijayawada 2024 flood demo, `ALGORITHM_VERSION = "satquery-evidence-v2.0.0"` outputs an auditable digest (`da8e5bdf27fe...` per run) linking scene checksums (`T1/T2/SAR`) directly to `total_changed_area_ha = 4135.45`.
5. **What to demonstrate:** Export the **Scientific Dossier (PDF)** from `/workbench` and point to Section 1 (`Ledger SHA-256`) and Section 2 (`Bands & SHA-256`).

### Q5. Why did you choose a hybrid physics + verification architecture instead of training an end-to-end Vision-Language Model (VLM)?
1. **Simple explanation:** A generative VLM cannot multiply real GeoTIFF pixel sizes to guarantee exact hectares, and a tiny college-scale training set cannot learn physics from scratch. Combining physical formulas (`NDWI`, `NDVI`, `σ0`) with deterministic checks gives predictable, auditable math on CPU in ~0.3–2 seconds.
2. **Technical explanation:** Radiometric equations (`McFeeters NDWI`, `Rouse NDVI`, `SAR sigma0 dB`), 2D FFT phase correlation, and morphological MMU filtering require zero massive GPU clusters, exhibit bounded deterministic runtime (`~330 ms–2036 ms` end-to-end in local testing), and never extrapolate physical units across uncalibrated bit-depths. Meanwhile, `MultimodalRSAdapter` remains optional auxiliary context.
3. **Actual source file / function:** `backend/app/evidence/pipeline.py`, `backend/app/processing/indices.py`, `backend/app/evidence/change_verifier.py`.
4. **Practical example:** In our held-out evaluation (`scripts/validate_evidence_pipeline.py`), physical 4-band NIR+MMU achieved `F1 = 0.6874` and `IoU = 0.5237` compared to RGB-only heuristics (`F1 = 0.1499`, `IoU = 0.0810`), with zero training overfitting risk.
5. **What to demonstrate:** Run `C:\Python314\python.exe scripts/validate_evidence_pipeline.py` in terminal to show sub-second real evaluation + ablation output.

### Q6. Can someone change a single pixel or verdict in the persisted ledger without detection?
1. **Simple explanation:** No—every input image and the final claim package get a cryptographic SHA-256 hash. Even flipping one character changes the hash completely.
2. **Technical explanation:** `build_scene_provenance` hashes every raw uploaded/cached byte buffer (`hashlib.sha256(file_bytes).hexdigest()`), and `build_claim_to_evidence_ledger` computes `sha256_evidence_hash` over canonicalized JSON (`sort_keys=True`) persisted to `outputs/{trace_id}/evidence_ledger.json` and SQLite (`traces.integrity_hash`).
3. **Actual source file / function:** `backend/app/evidence/provenance.py` (`build_scene_provenance`), `backend/app/evidence/ledger.py` (`build_claim_to_evidence_ledger`), `backend/app/services/db_service.py` (`save_trace`).
4. **Practical example:** In `outputs/{trace_id}/evidence_ledger.json`, `reproducibility.inputs_sha256` maps `T1_BASELINE`, `T2_FOLLOWUP`, `SAR_PRE`, `SAR_POST` to their exact binary digests.
5. **What to demonstrate:** Show `Provenance` hashes in `/workbench` Panel 1 and open `outputs/<trace_id>/evidence_ledger.json`.

---

## Section B: Remote Sensing Physics, Indices & Change Detection (Q7–Q16)

### Q7. How do you compute NDVI, NDWI, and NDBI, and what spectral bands are required?
1. **Simple explanation:** Green plants strongly bounce invisible Near-Infrared (`NIR / B08`) light and absorb Red (`B04`), while water strongly absorbs `NIR` and reflects Green (`B03`). By subtracting and dividing these bands, we isolate water and vegetation physically regardless of lighting level.
2. **Technical explanation:** Inside `compute_spectral_indices`:
   - `NDVI = (B08 - B04) / (B08 + B04 + 1e-5)`
   - `NDWI = (B03 - B08) / (B03 + B08 + 1e-5)` (McFeeters 1996)
   - `NDBI = (B11 - B08) / (B11 + B08 + 1e-5)` when `SWIR (B11)` is present; otherwise `0.65 * (B04 - B08)/(B04 + B08 + 1e-5) + 0.35 * (brightness - 0.25)` when using 4-band Sentinel-2 COGs (`[B02, B03, B04, B08]`). All outputs are clipped to `[-1.0, 1.0]`.
3. **Actual source file / function:** `backend/app/processing/indices.py` (`compute_spectral_indices`).
4. **Practical example:** Over Vijayawada's flooded Krishna basin (`2024-06-18` vs `2024-10-01`), Region `REG-01` recorded mean `ΔNDWI = +0.8225` and `ΔNDVI = -0.6055` because vegetated fields transitioned to standing water.
5. **What to demonstrate:** Click `REG-01` in Evidence Explorer on `/workbench` and read `Mean ΔNDWI` and `Mean ΔNDVI` alongside the `Index Δ` heatmap patch.

### Q8. What happens if a user uploads an ordinary 3-band RGB image without Near-Infrared (NIR)?
1. **Simple explanation:** The system does not pretend a regular camera or RGB image has infrared vision. It switches to a basic color ratio approximation, flags a warning in Check `C7`, and lowers the Evidence Strength score.
2. **Technical explanation:** When `scene.nir is None`, `compute_spectral_indices` sets `has_true_nir = False`, `is_rgb_proxy = True`, computes visible VARI-style vegetation proxy `(G - R)/(G + R)` and brightness-gated blue-red water proxy `(B - R)/(B + R)`. Downstream, Quality Gate logs `"No Near-Infrared (B08) Band Detected"` warning (`C7` emits `WARN`), blocking a `"Verified change candidate"` verdict (`verify_change_evidence` requires `c7_pass == True`), and Sensor Fidelity drops from `12.0` to `4.0` out of `12` NIR points.
3. **Actual source file / function:** `backend/app/processing/indices.py` (lines 62–94), `backend/app/evidence/change_verifier.py` (`C7`, lines 354–369).
4. **Practical example:** In `scripts/validate_evidence_pipeline.py`, running the same Vijayawada scene stripped to uint8 RGB dropped Flood Water F1 from `0.6874` (`IoU 0.5237`) down to `0.1499` (`IoU 0.0810`), proving why our `C7` guard is critical.
5. **What to demonstrate:** Upload any `.png` pair in `/workbench` (`Upload Scenes`) and inspect Check `C7` showing `WARN: Visible RGB only (no NIR/SWIR)`.

### Q9. How does your Sentinel-2 cloud and invalid-pixel masking work?
1. **Simple explanation:** Clouds and missing black tile borders are masked out in *both* Before and After images so a white cloud doesn't trick the detector into thinking land turned into concrete or water.
2. **Technical explanation:** `compute_cloud_mask` supports official Sentinel-2 `SCL` classes `[0, 1, 3, 8, 9, 10, 11]` if provided, and otherwise applies a reflectance neutrality + brightness filter (`brightness > 0.88 & whiteness > 0.90 & blue > 0.80`) plus no-data detection (`R==0 & G==0 & B==0`). `compute_joint_cloud_mask` intersects both masks (`valid_mask = ~(mask1 | mask2)`), so only pixels clear in **both** dates participate in differencing.
3. **Actual source file / function:** `backend/app/processing/cloud_mask.py` (`compute_cloud_mask`, `compute_joint_cloud_mask`).
4. **Practical example:** During live testing of `Vijayawada 2020-12-06` vs `2024-12-30` (`inv-94b1e4590b`), a partial Sentinel-2 swath cutoff produced `75.6%` masked zero-fill pixels; Quality Gate Check 7 immediately flagged `FAIL: Severe cloud/nodata obscuration (> 75%)` and set `suitability = UNSUITABLE`.
5. **What to demonstrate:** Run `Live Copernicus` `2020 -> 2024` for Vijayawada on `/workbench` to show Quality Gate catching `75.6%` swath/nodata obscuration live.

### Q10. How do you distinguish real cloud shadows from floodwater expansion?
1. **Simple explanation:** Cloud shadows look dark just like water, so any detected "water change" sitting right next to a masked cloud border gets flagged by Check `C3`. And if we also have radar (`Sentinel-1`), radar shoots straight through clouds and ignores shadows completely.
2. **Technical explanation:** Check `C3` (`Cloud & Shadow Edge Exclusion`) dilates the cloud mask by a `9×9` morphological kernel (`4 px` halo) and measures `cloud_halo_pct` of changed pixels falling inside that border (`warn` if `> 35.0%` or scene cloud `> 50.0%`). Furthermore, Check `C6` tests Sentinel-1 C-band `σ0` backscatter, which is unaffected by optical illumination or cloud shadows.
3. **Actual source file / function:** `backend/app/evidence/change_verifier.py` (`C3`, lines 124–151; `C6`, lines 254–335).
4. **Practical example:** A cloud shadow lying `2 pixels` from a cumulus cloud enters the `9×9` halo and triggers Check `C3` warning + alternative explanation `"Unmasked cloud shadows or thin cirrus edges"`.
5. **What to demonstrate:** Point to Checks `C3` and `C6` side-by-side in the **7-Check Verification Panel** on `/workbench`.

### Q11. How do you prevent global sunlight, exposure, or seasonal greenness changes from triggering fake alarms?
1. **Simple explanation:** If the whole photograph just got 20% brighter because of sun angle, every tree and road brightens together, while their physical greenness/water ratios (`NDVI`, `NDWI`) stay flat. Check `C4` catches that pattern and rejects it as an inconclusive exposure shift.
2. **Technical explanation:** Check `C4` (`Seasonal & Illumination Drift Test`) compares median shift on unchanged background `bg_mask` vs changed foreground `changed_mask` (`contrast_ratio >= 1.35x`) and computes Pearson correlation `r` between T1 and T2 brightness in the changed region. If `r >= 0.96` with `|ΔNDVI| < 0.025` and `|ΔNDWI| < 0.025`, it marks `is_multiplicative_exposure_only = True`, blocking `"Verified change candidate"` and returning `"Inconclusive observation"`.
3. **Actual source file / function:** `backend/app/evidence/change_verifier.py` (`C4`, lines 156–203).
4. **Practical example:** Multiplying the Vijayawada `T1` scene by `1.22×` in `scripts/validate_evidence_pipeline.py` triggered Check `C4` (`WARN`) and downgraded verdict cleanly to `"Inconclusive observation"` (`Evidence Strength 79.0/100`).
5. **What to demonstrate:** Show the `global_exposure_drift_1_22x` entry inside `outputs/validation_real_flood.json` or `scripts/validate_evidence_pipeline.py`.

### Q12. How do you remove salt-and-pepper noise from change masks?
1. **Simple explanation:** Single isolated pixels flicking on across a field are almost always sensor noise or mixed edges. We erase any tiny change group smaller than `9` connected pixels (`Minimum Mapping Unit`) and require real changes to form at least one coherent patch of `20+` pixels.
2. **Technical explanation:** `detect_surface_changes` applies connected-component Minimum Mapping Unit filtering (`min_mapping_unit_pixels = 9`, which equals `0.09 ha` at `10m` GSD or `~0.63 ha` at `26.5m` overview GSD) before assembling mutually exclusive class masks (`water_increase`, `water_decrease`, `builtup`, `veg_increase`, `veg_decrease`). Then Check `C2` inspects 8-connected components, requiring `>= 1` cluster `>= 20 px` and largest-20-cluster coverage ratio `>= 45%`.
3. **Actual source file / function:** `backend/app/processing/change_detection.py` (`detect_surface_changes`, `_filter_small_noise`), `backend/app/evidence/change_verifier.py` (`C2`).
4. **Practical example:** Adding joint cloud masking + `9-px` MMU reduced false positives on the Vijayawada held-out split from `9,410 px` (raw unfiltered `ΔNDWI`) down to `6,113 px` (`35%` FP reduction) while increasing IoU from `0.5028` to `0.5237`.
5. **What to demonstrate:** Compare `raw_delta_ndwi_unfiltered` vs `proposed_multiband_nir_mmu` rows in `scripts/validate_evidence_pipeline.py` output.

### Q13. How does bi-temporal class priority resolve conflicts if a pixel crosses two index thresholds?
1. **Simple explanation:** Floodwater is checked first, then dried water, then new buildings/roads, and finally vegetation changes, so each pixel gets assigned to one clear category instead of double-counting areas.
2. **Technical explanation:** Inside `detect_surface_changes` (`change_detection.py:107-166`), boolean masks explicitly exclude higher-priority classes (`~raw_water_inc`, `~raw_water_dec`, `~raw_builtup`, `~raw_veg_inc`) before assembling a mutually exclusive `uint8` `classified` mask (`1=Builtup, 2=Veg Inc, 3=Veg Dec, 4=Water Inc, 5=Water Dec`). Consequently, total changed pixel count equals the exact sum of class pixel counts.
3. **Actual source file / function:** `backend/app/processing/change_detection.py` (`detect_surface_changes`, lines 107–168).
4. **Practical example:** A vegetated riverbank that flooded (`ΔNDVI < -0.05` AND `ΔNDWI > +0.10`) is cleanly classified once under `water_increase` instead of counting both as vegetation loss and inundation.
5. **What to demonstrate:** Inspect **Panel 4 (Spatial Measurement)** on `/workbench` and verify class breakdowns sum cleanly to total changed pixels.

### Q14. How do you detect and process Sentinel-1 C-Band SAR radar water & buildings?
1. **Simple explanation:** Calm floodwater acts like a mirror for radar beams: the radar signal bounces *away* from the satellite instead of back to it, making flooded areas look much darker in decibels (`dB`). Metal roofs and concrete walls create right-angle corner reflections, making new buildings look brighter.
2. **Technical explanation:** `_sar_to_sigma0_db` converts linear Sentinel-1 RTC backscatter (`float32` linear `γ0` from Planetary Computer or normalized `uint16 / 10000`) via `10 * log10(max(gamma, 1e-5))`. Check `C6` corroborates optical water expansion if `>= 35%` of flooded pixels drop `< -1.0 dB` (with background-adjusted `Δσ0 <= -1.0 dB`) OR if `>= 55%` show post-flood specular darkness `σ0 < -13.0 dB` with `<= -2.0 dB` contrast relative to surrounding dry land. Built-up expansion requires `Δσ0 >= +0.8 dB` over background.
3. **Actual source file / function:** `backend/app/evidence/change_verifier.py` (`_sar_to_sigma0_db`, lines 254–335).
4. **Practical example:** Over Vijayawada's 2024 Krishna flood (`S1A 2024-08-20` vs `2024-09-01`), Check `C6` passes (`CORROBORATED`), and Region `REG-01` records exact radar metrics inside Evidence Explorer.
5. **What to demonstrate:** Toggle **SAR View** in `/workbench` Panel 2 and inspect `C6: Independent SAR Sensor Corroboration`.

### Q15. What happens if optical and radar results disagree?
1. **Simple explanation:** SatQuery AI never suppresses disagreements. If radar shows bright rough backscatter where optical water index is high (such as flooded trees or wind-whipped waves), `C6` marks `WEAK_OR_CONFLICTING` and lowers the Evidence Strength score.
2. **Technical explanation:** If neither temporal `Δσ0` drop nor specular `σ0 < -13 dB` threshold passes on optical `water_increase_mask`, `sar_corroboration_status` is set to `"WEAK_OR_CONFLICTING"`, Check `C6` emits `WARN`, `alt_explanations` appends `"Optical water signature is only weakly corroborated by C-band SAR (possible flooded vegetation / wind roughness)"`, and the SAR score factor drops from `15.0` to `3.0` out of `15`.
3. **Actual source file / function:** `backend/app/evidence/change_verifier.py` (`C6` lines 302–315), `backend/app/evidence/uncertainty.py` (lines 84–90).
4. **Practical example:** Flooded mangrove or tall paddy stems cause SAR double-bounce volume scattering rather than calm specular reflection, which `C6` transparently reports as an anomaly rather than forcing agreement.
5. **What to demonstrate:** Walk judges through lines 302–315 of `change_verifier.py` or describe how `WEAK_OR_CONFLICTING` impacts Uncertainty Factor 5.

### Q16. Why not just report a built-up change using Sentinel-2 `NDBI` alone?
1. **Simple explanation:** Dry plowed soil and harvested fields look a lot like bare concrete in red/near-infrared ratios. That's why our built-up detector checks spectral neutrality and why Sentinel-1 radar (`+0.8 dB` corner reflection) helps separate real buildings from bare dirt.
2. **Technical explanation:** `detect_surface_changes` checks `is_neutral_builtup` alongside brightness rise (`> 0.28`) and negative `ΔNDVI`, while `C6` evaluates SAR dihedral double-bounce increase (`>= +0.8 dB` above unchanged background) when SAR is present. Without SWIR (`B11`), bare dry soil remains a documented confounder in `KNOWN_LIMITATIONS.md`.
3. **Actual source file / function:** `backend/app/processing/change_detection.py` (lines 116–130), `backend/app/evidence/change_verifier.py` (lines 315–335).
4. **Practical example:** Dry sandy riverbeds in summer vs post-flood exposure shift are checked against `ΔNDWI` and `is_neutral_builtup` tolerances before labeling `builtup_mask`.
5. **What to demonstrate:** Explain `detect_surface_changes` built-up condition + `C6` dihedral check, and point honestly to our `B11 SWIR` roadmap item in `docs/KNOWN_LIMITATIONS.md`.

---

## Section C: Spatial Alignment, CRS & Measurement Verification (Q17–Q24)

### Q17. How do you detect and fix image misalignment before comparing two satellite dates?
1. **Simple explanation:** Even a 3-pixel camera shift creates fake glowing outlines along every road and riverbank if you subtract images blindly. We use a mathematical frequency-domain trick (`2D FFT Phase Correlation`) to measure exact `(dx, dy)` drift and line the pixels back up before computing changes.
2. **Technical explanation:** `estimate_registration_shift` applies a 2D separable Hanning taper to zero-mean luminance gradients of `T1` and `T2`, computes normalized cross-power spectrum `F1 * conj(F2) / |F1 * conj(F2)|`, and locates the inverse-FFT delta peak `(dy, dx)`. When shift exceeds `0.5 px` (within `25%` of image dimension), `align_scenes` shifts `T1` (`shift_corrected = True`) before spectral differencing.
3. **Actual source file / function:** `backend/app/processing/alignment.py` (`estimate_registration_shift`, `align_scenes`).
4. **Practical example:** In adversarial test `misregistration_4x3px_same_scene`, shifting `T1` by `(4, 3)` pixels yielded `detected_fft_shift_px = [-4.0, -3.0]`, auto-corrected alignment, and resulted in `"No supported change detected"` (`0` false flooded hectares).
5. **What to demonstrate:** Run `scripts/validate_evidence_pipeline.py` or view `tests/test_evidence_pipeline.py` (`test_fft_shift_detection_and_rejection`).

### Q18. What if an uploaded pair has subtle rotation or non-translational warping that FFT shift cannot fix?
1. **Simple explanation:** Check `C5` specifically looks for thin hollow outlines hugging roads and walls from `T1`. If `> 72%` of detected changes trace static building/river edges, `C5` warns that geometric shift—not real ground change—is likely happening.
2. **Technical explanation:** Check `C5` (`Misregistration Edge-Ring Check`) computes Sobel gradient magnitude `hypot(gx, gy)` over `T1` grayscale, builds an `edge_zone` above the `82nd` percentile, and flags `WARN` if residual shift `> 3.5 px` OR `edge_overlap_pct > 72.0%`. This blocks `"Verified change candidate"` even if shift was only partial.
3. **Actual source file / function:** `backend/app/evidence/change_verifier.py` (`C5`, lines 209–242).
4. **Practical example:** Rotated scenes produce crescent-shaped edge artifacts along coastlines and canals, spiking Sobel edge overlap above 72% and forcing `"Inconclusive observation"`.
5. **What to demonstrate:** Point to `C5` rule thresholds (`Residual shift <= 3.5px and edge-overlap <= 72%`) in `/workbench` Verification Panel.

### Q19. How do you compute physical area in hectares accurately without guessing pixel size?
1. **Simple explanation:** We inspect the GeoTIFF file's internal map metadata (`CRS` + scale tags or corner Lat/Lon coordinates) to calculate the exact ground width and height of one pixel in meters, multiply by changed pixels, and divide by `10,000` square meters per hectare.
2. **Technical explanation:** `compute_pixel_dimensions_meters` in `provenance.py` extracts metric pixel dimensions from projected `ModelPixelScaleTag` (e.g., UTM meters) or computes geodesic WGS84 extent (`haversine_km`) divided by `(width, height)`. Inside `verify_spatial_measurement`, `area_per_px_m2 = eff_w * eff_h`, `total_m2 = changed_px * area_per_px_m2`, and `total_ha = total_m2 / 10000.0`, returning the exact formula string for UI and PDF display.
3. **Actual source file / function:** `backend/app/evidence/provenance.py` (`compute_pixel_dimensions_meters`), `backend/app/evidence/measurement.py` (`verify_spatial_measurement`).
4. **Practical example:** On Vijayawada 2024 (`512×512` over `[80.58, 16.45, 80.71, 16.57]`), `58,896 changed px × (27.10 m × 25.91 m = 702.16 m²/px) = 41,354,474.26 m² ÷ 10,000 = 4,135.45 ha`.
5. **What to demonstrate:** Point to **Panel 4 (Spatial Measurement)** on `/workbench`, where the full arithmetic equation renders visibly for judges.

### Q20. What happens if someone uploads a plain screenshot `.png` or `.jpg` without GPS or GeoTIFF tags?
1. **Simple explanation:** You cannot calculate square meters from an uncalibrated phone screenshot—you wouldn't know if one pixel is 1 meter wide or 1 kilometer wide! Our system blocks hectare numbers completely and reports pixel counts only.
2. **Technical explanation:** When `prov2.is_georeferenced == False`, Quality Gate raises `WARN: Unreferenced pixel raster` and `can_compute_physical_area = False`. `verify_spatial_measurement` enforces an explicit early return setting `area_reported = False`, `total_changed_area_ha = None`, `blocked_reason = "No reliable geospatial resolution or CRS metadata in input image."`
3. **Actual source file / function:** `backend/app/evidence/measurement.py` (`verify_spatial_measurement`, lines 30–50), `backend/app/evidence/quality_gate.py` (lines 99–105).
4. **Practical example:** Tested automatically in `tests/test_evidence_pipeline.py` and `unreferenced_png_upload` inside `scripts/validate_evidence_pipeline.py` (`area_reported: false`).
5. **What to demonstrate:** Show `measurement.blocked_reason` in `outputs/validation_real_flood.json` or upload a `.png` pair in `/workbench` (`Upload Scenes` tab).

### Q21. How do you ensure `T1` and `T2` cover the exact same geographic location before comparing them?
1. **Simple explanation:** Before doing any math, we check the GPS bounding boxes of both files, check if their coordinate systems (`CRS`) match, check if their pixel resolutions are compatible, and ensure their overlap is at least 25%.
2. **Technical explanation:** `align_scenes` computes rectangular intersection of `scene1.bbox` and `scene2.bbox` (`overlap_percentage`). `evaluate_quality_gate` runs Check 3 (blocks `FAIL` if `prov1.crs != prov2.crs`), Check 4 (blocks `FAIL` if `max(GSD)/min(GSD) > 2.0x`), Check 5 (blocks `FAIL` if chronology inverted `T1 > T2`), and Check 6 (blocks `FAIL` if `overlap < 25%`).
3. **Actual source file / function:** `backend/app/processing/alignment.py` (`align_scenes`), `backend/app/evidence/quality_gate.py` (`evaluate_quality_gate`), `backend/app/utils/image_io.py` (`check_spatial_compatibility`).
4. **Practical example:** In `/api/v1/analyze` and `/api/v2/investigate`, uploading two scenes from different cities or mismatched UTM zones stops cleanly with `UNSUITABLE` / `400` spatial incompatibility error.
5. **What to demonstrate:** Point to Checks `3–6` in `/workbench` **Quality Gate** table.

### Q22. How did you fix the old bug where uploading an image showed a wrong location or old address on the map?
1. **Simple explanation:** Earlier code fell back to a default city location or old session cache if an image lacked GPS data, and sometimes guessed place names from filenames. Now we parse real GeoTIFF/EXIF metadata fresh on every upload, never read location from filenames, and say `"Location metadata unavailable"` if none exists.
2. **Technical explanation:** `extract_raster_metadata` (`image_io.py`) and `build_scene_provenance` (`provenance.py`) extract TIFF `GeoKeyDirectoryTag`, `ModelTiepointTag` + `ModelPixelScaleTag` (with `latlon_to_utm` / inverse UTM->WGS84 math for EPSG `326xx/327xx`), or EXIF GPS tags per request, returning `bbox = None` when absent rather than reusing prior session state or filename strings.
3. **Actual source file / function:** `backend/app/utils/image_io.py` (`extract_raster_metadata`), `backend/app/evidence/provenance.py` (`build_scene_provenance`), `backend/app/providers/open_cog_client.py` (`_utm_to_latlon`).
4. **Practical example:** Uploading an unreferenced PNG leaves map coordinates cleared/unavailable instead of jumping to Vijayawada or a previous demo preset.
5. **What to demonstrate:** Explain metadata-first parsing and inspect a GeoTIFF's extracted `bbox` and `crs` in Provenance Panel 1.

### Q23. How do you ensure `T1` is always earlier than `T2` in historical comparisons?
1. **Simple explanation:** In both the Copernicus loader and the Quality Gate, dates are strictly ordered earliest-first (`T1 < T2`). If someone passes an inverted pair (`2026` before `2025`), Quality Gate stops the run.
2. **Technical explanation:** `CopernicusService.compare_historical_years` swaps/sorts candidate acquisitions chronologically so `t1_scene.date < t2_scene.date` before `load-pair`. Inside `evaluate_quality_gate` Check 5 (`Acquisition Chronology`), `dt1 > dt2` appends a blocking `FAIL` (`"Chronology inverted: T1 is later than T2"`) setting `suitability = "UNSUITABLE"`.
3. **Actual source file / function:** `backend/app/services/copernicus_service.py`, `backend/app/evidence/quality_gate.py` (Check 5, lines 144–174).
4. **Practical example:** Selecting `2020` and `2024` in `/workbench` Live Copernicus cleanly maps `T1 Baseline = 2020-12-06` and `T2 Follow-up = 2024-12-30`.
5. **What to demonstrate:** Run Live Copernicus search (`2020` vs `2024`) on `/workbench` and verify `Ready: 2020-12-06 vs 2024-12-30`.

### Q24. What does GeoJSON export in your ledger do, and how can GIS analysts use it?
1. **Simple explanation:** Instead of trapping detected changes inside static screenshots, SatQuery AI converts every confirmed change cluster (`REG-01`, `REG-02`, etc.) into standard geographic `WGS84` polygons (`GeoJSON`) that can be plotted on Leaflet or opened directly in QGIS.
2. **Technical explanation:** `extract_region_evidence_patches` (`ledger.py`) finds 8-connected change clusters (`>= 15 px`), maps pixel bounding boxes `[xmin, ymin, xmax, ymax]` to geographic `[min_lon, min_lat, max_lon, max_lat]` via `_pixel_box_to_wgs84` when `prov2.bbox` exists, attaches metrics (`area_ha`, `mean_delta_ndwi`, `mean_sar_delta_db`), and emits a standard RFC 7946 `FeatureCollection`.
3. **Actual source file / function:** `backend/app/evidence/ledger.py` (`extract_region_evidence_patches`, `_pixel_box_to_wgs84`).
4. **Practical example:** On `/workbench`, switching **Panel 2** to **`Leaflet Map & Polygons`** renders each `REG-xx` polygon directly over the Vijayawada Krishna River corridor with interactive popups.
5. **What to demonstrate:** Switch to **`Leaflet Map & Polygons`** tab in `/workbench` and click a highlighted change polygon on the map.

---

## Section D: Live Satellite APIs, Open COGs & Data Provenance (Q25–Q30)

### Q25. Which satellite APIs only search metadata, and which ones actually download real satellite pixels?
1. **Simple explanation:** Searching Copernicus STAC just gives us a catalog list and small JPEG preview photos—like reading a book cover. To analyze real floodwater, `OpenCOGClient` reads the actual multi-band 16-bit GeoTIFF pixels from AWS Earth Search and Microsoft Planetary Computer.
2. **Technical explanation:**
   - **Metadata/Catalog Discovery (`CopernicusSTACClient`):** Queries `https://catalogue.dataspace.copernicus.eu/stac/search` (or Resto fallback) across Sentinel-1 (`2014+`) and Sentinel-2 (`2015+`).
   - **Unauthenticated Scientific Pixel Retrieval (`OpenCOGClient`):** Queries Element 84 Earth Search (`https://earth-search.aws.element84.com/v1/search`) for Sentinel-2 L2A COGs (`[B02, B03, B04, B08]` uint16 at `20m` overview) and Microsoft Planetary Computer (`https://planetarycomputer.microsoft.com/api/stac/v1/search`) + public SAS tokens for Sentinel-1 GRD RTC (`VV, VH`).
   - **Authenticated Pixel Retrieval (`CopernicusProcessClient`):** Supports `https://sh.dataspace.copernicus.eu/api/v1/process` when CDSE OAuth credentials are configured in `.env`, falling back transparently to `OpenCOGClient`.
3. **Actual source file / function:** `backend/app/providers/stac_client.py`, `backend/app/providers/open_cog_client.py`, `backend/app/providers/process_client.py`.
4. **Practical example:** Without any `.env` OAuth credentials, `POST /api/v1/copernicus/load-pair` downloads genuine 4-band Sentinel-2 scenes (`e.g., 2019-11-27` vs `2025-12-30`) and 2-band Sentinel-1 RTC scenes (`2020-11-14` vs `2026-12-08`) into `data/copernicus_cache/process_rasters/`.
5. **What to demonstrate:** Inspect `data/copernicus_cache/process_rasters/` files or trigger a Live Copernicus load on `/workbench`.

### Q26. How do HTTP Range requests read a 5 km × 5 km crop from a huge Sentinel-2 COG without downloading the entire 1 GB satellite tile?
1. **Simple explanation:** A Cloud-Optimized GeoTIFF stores internal image tiles like chapters in a book with an index at the front. We read only the small header index first, then ask AWS for *only* the compressed tiles covering our target city (`Vijayawada`).
2. **Technical explanation:** `OpenCOGClient` uses persistent `httpx.Client` HTTP/1.1 Keep-Alive connections with `Range: bytes=...` headers (`retry backoff` x3) to fetch the TIFF header and `20m` overview IFD metadata (`TileOffsets` / `TileByteCounts`), projects the AOI bbox from `EPSG:4326` to tile UTM via `latlon_to_utm`, decompresses only intersecting DEFLATE tiles in Python/NumPy, and crops to the requested `512×512` bbox.
3. **Actual source file / function:** `backend/app/providers/open_cog_client.py` (`latlon_to_utm`, Keep-Alive COG tile reader).
4. **Practical example:** A full 100 km × 100 km Sentinel-2 product is ~800 MB across bands, whereas HTTP Range overview cropping transfers only a few megabytes across `[B02, B03, B04, B08]` in seconds.
5. **What to demonstrate:** Explain how `tifffile` / `Range` reads convert cloud-native 100 km tiles into localized `512×512×4` scientific rasters on demand.

### Q27. Why did you write a custom pure-NumPy TIFF `Predictor=3` decoder for Sentinel-1 RTC data?
1. **Simple explanation:** Microsoft Planetary Computer compresses floating-point radar files using floating-point byte shuffling (`Predictor=3`), which normally fails unless extra C++ codecs (`imagecodecs`) are installed on Windows. We implemented a pure-NumPy decoder so S1 radar works out-of-the-box on any machine.
2. **Technical explanation:** Standard `zlib` decompresses the raw byte stream, after which TIFF `Predictor=3` stores all `bytes[0..3]` MSBs-to-LSBs interleaved horizontally along each tile row (`differenced = np.cumsum(..., axis=1)` before byte re-interleaving into IEEE-754 `float32`). Writing this natively in NumPy (`open_cog_client.py`) eliminates Windows binary dependency crashes when reading `sentinel-1-rtc` COGs.
3. **Actual source file / function:** `backend/app/providers/open_cog_client.py` (Planetary Computer S1-RTC tile decoder).
4. **Practical example:** Successfully decoded cached `S1A` (`2020-11-14`) and `S1D` (`2026-12-08`) plus `2024-08-20` & `2024-09-01` Vijayawada `float32` backscatter tiles with zero external codec failures.
5. **What to demonstrate:** Inspect `data/copernicus_cache/process_rasters/S1A_20240901_VJA_*.tif` or run `test_load_pair_workflow.py`.

### Q28. From which years is satellite data available in SatQuery AI?
1. **Simple explanation:** Copernicus archive search supports **Sentinel-1 SAR from 2014 onwards** and **Sentinel-2 Optical from 2015 onwards** up to the current year—never silently substituting newer dates when you ask for an old year like 2020.
2. **Technical explanation:** `CopernicusSTACClient.ARCHIVE_START_YEAR` strictly enforces `{"sentinel-1": 2014, "sentinel-2": 2015}`. Queries before mission launch return `[]` cleanly, while valid years filter `[YYYY-01-01, YYYY-12-31]` across CDSE STAC / Resto and match real `datetime` strings without substituting 2025/2026 dates.
3. **Actual source file / function:** `backend/app/providers/stac_client.py` (`ARCHIVE_START_YEAR`, `CopernicusSTACClient.search_scenes`).
4. **Practical example:** Searching `Vijayawada`, `sentinel-2`, `2020` and `2024` retrieves real `2020-12-06` vs `2024-12-30` scenes.
5. **What to demonstrate:** Switch to **Live Copernicus** on `/workbench`, set `2020` and `2024`, and click **Search**.

### Q29. Why didn't you use Google Earth Engine or Esri World Imagery tiles for scientific calculations?
1. **Simple explanation:** Esri/Google map tiles are pretty compressed RGB pictures without infrared (`B08`) or exact capture dates—fine for looking at streets, terrible for scientific flood proof. And Google Earth Engine requires private OAuth user billing/research projects.
2. **Technical explanation:** Web Mercator XYZ tiles mix multi-year mosaics and strip 16-bit radiometric calibration, violating single-date provenance and producing false deltas. Open AWS Earth Search COGs + Planetary Computer RTC + CDSE STAC preserve native Level-2A surface reflectance `[0..10000]`, exact UTC timestamps, UTM CRS tags, and public zero-key accessibility.
3. **Actual source file / function:** `docs/DATA_PROVENANCE.md`, `backend/app/providers/open_cog_client.py`.
4. **Practical example:** Even Esri aerial basemap overlays in `/workbench` (`Leaflet Map & Polygons`) act purely as visual geographic context beneath extracted GeoJSON change polygons—never touching pixel math.
5. **What to demonstrate:** Point to `Leaflet Map & Polygons` vs `Evidence Overlay` tabs on `/workbench`.

### Q30. What if the venue has no internet access during our live demo?
1. **Simple explanation:** We cached verified multi-band ESA Copernicus GeoTIFF packages locally inside the repo (`data/copernicus_cache/process_rasters/`), so the **Verified Real Demo** tab on `/workbench` runs every calculation, 7 verification checks, SAR corroboration, and PDF generation live in `< 2 seconds` completely offline.
2. **Technical explanation:** `VERIFIED_DEMO_CASES` (`vijayawada_flood_2024_verified` and `vijayawada_multiyear_2020_2024_verified`) loads actual GeoTIFF binaries from disk—never hardcoded JSON results—and executes the exact same `run_evidence_investigation` code path as uploaded or live-fetched files.
3. **Actual source file / function:** `backend/app/evidence/demo_packages.py` (`VERIFIED_DEMO_CASES`, `load_verified_demo_case`), `backend/app/evidence/pipeline.py`.
4. **Practical example:** Disabling Wi-Fi does not affect running `vijayawada_flood_2024_verified`, clicking `REG-01`..`REG-06`, or exporting `SatQuery_EvidenceDossier_*.pdf`.
5. **What to demonstrate:** Click **Run Verified Investigation** on `/workbench` and note `100%` live deterministic calculation (`~2.0s` execution trace).

---

## Section E: AI/ML Models, Validation & Uncertainty (Q31–Q37)

### Q31. Tell us honestly: Is `MultimodalRSAdapter` trained on the full BigEarthNet dataset?
1. **Simple explanation:** No, and we state that openly in both the code and UI! The bundled PyTorch adapter (`bigearthnet_adapter.pt`) was trained on a small local manifest of 15 synthetic 128×128 patches to demonstrate dual-stream architecture and CPU runtime portability—not the external 464K-patch BigEarthNet archive.
2. **Technical explanation:** `scripts/prepare_bigearthnet_adaptation.py` generates `15` deterministic 128×128 optical+SAR patches across `train/val/test` splits for 19 CORINE classes. `train_adaptation_adapter.py` trains `MultimodalRSAdapter` (`1,377,893` bytes weights) using `AdamW (lr=1e-3)` and `BCEWithLogitsLoss + InfoNCE` for `20` epochs (`model_card_bigearthnet.json`). Inside `v2` (`pipeline.py:252-259`), its output is strictly boxed under `claim_ledger.model_predictions` with an explicit disclaimer so it **never** affects verification verdicts or area numbers.
3. **Actual source file / function:** `backend/app/models/adaptation/adapter.py` (`MultimodalRSAdapter`), `backend/app/models/model_card_bigearthnet.json`, `scripts/prepare_bigearthnet_adaptation.py`, `backend/app/evidence/pipeline.py` (lines 247–259).
4. **Practical example:** Reading `claim_ledger.model_predictions.disclosure`: `"Auxiliary neural classification trained on synthetic/small adaptation patches; NOT used for area or verification verdicts."`
5. **What to demonstrate:** Show `model_card_bigearthnet.json` and emphasize how architectural isolation prevents ML overclaiming.

### Q32. Explain the architecture of `MultimodalRSAdapter` layer by layer.
1. **Simple explanation:** It has two small convolutional "eyes"—one reading 3 optical color channels and one reading 2 radar polarizations (`VV, VH`)—plus a fusion gate combining them into a 256-number summary vector to score 19 European land-cover types (`CORINE`).
2. **Technical explanation:** `MultimodalRSAdapter` (`embed_dim=256`, `num_classes=19`):
   - `optical_stem`: `Conv2d(3->32, k3, s2, p1) -> BN -> GELU -> Conv2d(32->64, k3, s2, p1) -> BN -> GELU -> AdaptiveAvgPool2d(1,1) -> Flatten -> Linear(64, 256)` + L2 norm.
   - `sar_stem`: identical stride-2 CNN accepting `2` channels (`VV, VH`).
   - `fusion_gate`: `Linear(512, 256) -> LayerNorm -> GELU -> Linear(256, 256)`.
   - Dual heads: `classifier` (`Linear(256, 19)`) and `text_projection` (`Linear(256, 256)`).
3. **Actual source file / function:** `backend/app/models/adaptation/adapter.py` (`MultimodalRSAdapter.__init__`, `encode_optical`, `encode_sar`, `forward`).
4. **Practical example:** Passes `(1, 3, H, W)` optical + `(1, 2, H, W)` SAR tensors forward cleanly in milliseconds on CPU during `pipeline.py` Step 9.
5. **What to demonstrate:** Open `backend/app/models/adaptation/adapter.py` lines 43–97 or inspect `evidence_ledger.json` `model_predictions`.

### Q33. "How do you know your flood detection result is actually true?"
1. **Simple explanation:** Three proofs: (1) our method passes quantitative Precision/Recall/F1/IoU checks on a spatially separated half of a real 2024 Vijayawada satellite scene (`F1=0.6874` vs `0.1499` for plain RGB), (2) an independent Sentinel-1 radar sensor independently confirms floodwater backscatter drop, and (3) three adversarial stress tests prove it rejects shifted copies, brightness changes, and unreferenced PNGs.
2. **Technical explanation:** `scripts/validate_evidence_pipeline.py` holds out the bottom half (`rows 256:512`, `131,072 px`) spatially disjoint from top rows (`0:256`) and measures against a joint `NDWI > 0.12 & pre < 0.0 & SAR σ0 < -12.5 dB` physical reference (`9,516 px / 668.18 ha`). Measured results:
   - RGB heuristic baseline: `Precision 0.2797, Recall 0.1024, F1 0.1499, IoU 0.0810`
   - Raw unfiltered `ΔNDWI`: `Precision 0.5028, Recall 1.0000, F1 0.6692, IoU 0.5028`
   - Proposed 4-band NIR + Cloud Mask + MMU: **`Precision 0.5725, Recall 0.8601, F1 0.6874, IoU 0.5237`**.
3. **Actual source file / function:** `scripts/validate_evidence_pipeline.py` (`run_validation`, `compute_binary_metrics`), `outputs/validation_real_flood.json`, `docs/VALIDATION_AND_EXPERIMENTS.md`.
4. **Practical example:** We transparently acknowledge `6,113` false positives relative to the strict Sep 1 SAR threshold because the Oct 1 optical scene reflects post-September standing water and wet shoreline differences—and no external field shapefile is claimed.
5. **What to demonstrate:** Run `C:\Python314\python.exe scripts/validate_evidence_pipeline.py` live and display its JSON table.

### Q34. Why did you compute Precision, Recall, and F1 on only the bottom half of Vijayawada instead of the whole image?
1. **Simple explanation:** If you tune your thresholds on an entire image and test on the same pixels, that's cheating (**spatial data leakage**). Splitting the top and bottom halves keeps the test region completely unseen during threshold inspection.
2. **Technical explanation:** `test_slice = (slice(256, 512), slice(0, 512))` strictly isolates the `256×512` test quadrant (`131,072` pixels) from the upper half (`rows 0:256`), guaranteeing zero pixel overlap when benchmarking `detect_surface_changes` against `rgb_only_heuristic` and `raw_delta_ndwi_unfiltered`.
3. **Actual source file / function:** `scripts/validate_evidence_pipeline.py` (lines 60–75).
4. **Practical example:** Notice how even on spatially unseen terrain south of the upper canal corridor, NIR+MMU improved Precision by `+6.97%` over raw `ΔNDWI` (`0.5028 -> 0.5725`).
5. **What to demonstrate:** Highlight lines 60–61 in `validate_evidence_pipeline.py` and Section 2 of `docs/VALIDATION_AND_EXPERIMENTS.md`.

### Q35. Your Evidence Strength score on Vijayawada 2024 is `99.9 / 100`. Does that mean there is a 99.9% probability of flooding?
1. **Simple explanation:** **No!** And we built a warning right into the UI saying *"Not a calibrated probability."* `99.9/100` means all 5 data-quality & physics checks scored high—clear skies, zero alignment shift, true `B08` NIR + GeoTIFF scale, 7 checks passed, and Sentinel-1 radar corroborated it.
2. **Technical explanation:** `assess_evidence_strength` sets `is_calibrated_probability = False` and exposes an itemized additive decomposition (`max 20 + 20 + 20 + 25 + 15 = 100`). Because converting an heuristic score into true calibrated posterior probability requires Platt scaling or isotonic regression against thousands of independent ground-surveyed polygons (not yet bundled), the system avoids deceptive probability labels.
3. **Actual source file / function:** `backend/app/evidence/uncertainty.py` (`assess_evidence_strength`, `EvidenceStrengthAssessment`), `backend/app/evidence/schemas.py` (line 137).
4. **Practical example:** In the `Vijayawada 2020 -> 2024` swath-cut test (`inv-94b1e4590b`), Evidence Strength transparently dropped to `58.9/100` with explicit factor breakdown showing Atmospheric Clarity + SAR penalties.
5. **What to demonstrate:** Point to the 5 progress bars and `"is_calibrated_probability: False"` disclosure in `/workbench` **Panel 4 (Evidence Strength Decomposition)**.

### Q36. What are the 4 explicit verification verdicts, and can the system ever say "Inconclusive"?
1. **Simple explanation:** Instead of a blind Yes/No, SatQuery AI outputs one of four honest verdicts: **Verified change candidate**, **Probable change**, **Inconclusive observation**, or **No supported change detected**.
2. **Technical explanation:** At the end of `verify_change_evidence`:
   - If `C1` fails -> `"No supported change detected"`
   - If `C1, C2, C3, C4, C5, C7` all pass AND (`SAR == CORROBORATED` or `0 warnings`) -> `"Verified change candidate"`
   - If `C4` flags multiplicative solar illumination scaling -> `"Inconclusive observation"`
   - If `C1` passes, `0` fails, and `<= 2` warnings (e.g. single-sensor mode or RGB proxy) -> `"Probable change"`
   - Otherwise -> `"Inconclusive observation"`.
3. **Actual source file / function:** `backend/app/evidence/change_verifier.py` (lines 373–412).
4. **Practical example:** Single-sensor RGB uploads without SAR drop safely to `"Probable change"` or `"Inconclusive observation"` rather than pretending full confirmation.
5. **What to demonstrate:** Compare the two live `/workbench` runs (`inv-085dc45ebc` -> `Verified change candidate` vs `inv-94b1e4590b` -> `Inconclusive observation`).

### Q37. What happens if someone compares `Sentinel-2 Optical` (`2020`) directly against `Sentinel-1 SAR` (`2024`) for change detection?
1. **Simple explanation:** That's apples vs oranges—one measures sunlight color and one measures radar bounce! Comparing them directly via pixel subtraction produces nonsense, so Optical-SAR goes to dedicated structural/corroboration paths (`C6` or `OpticalSARFusionTool`), not optical pixel subtraction.
2. **Technical explanation:** `BiTemporalChange` & `/api/v2/investigate` operate on matched spectral pre/post scenes and treat `SAR_PRE`/`SAR_POST` strictly as an **independent corroboration track** in Check `C6` (`sar_pre` vs `sar_post` converted to `Δσ0 dB`). Cross-modal single-pair inputs in `/` are validated for true dual modality and handled separately via `OpticalSARFusionTool`.
3. **Actual source file / function:** `backend/app/evidence/change_verifier.py` (`C6`), `backend/app/tools/fusion_tool.py`, `backend/app/utils/image_io.py` (`extract_optical_sar_from_package`).
4. **Practical example:** Supplying only `T1` and `T2` optical scenes sets `C6 = NOT_AVAILABLE_SINGLE_SENSOR` cleanly without inventing radar numbers.
5. **What to demonstrate:** Point to `SAR: NOT_AVAILABLE_SINGLE_SENSOR` badge on Live Copernicus optical-only runs.

---

## Section F: Engineering, Persistence, Security, Testing & Scaling (Q38–Q42)

### Q38. How does database persistence work, and do traces survive a server restart?
1. **Simple explanation:** Every analysis trace and investigation ledger is saved immediately to a lightweight SQLite database (`data/traces.db`) and disk artifacts (`outputs/{trace_id}/`), so even if the server restarts, you can still look up old traces and regenerate PDFs.
2. **Technical explanation:** `DatabaseService` (`db_service.py`) opens SQLite with `PRAGMA journal_mode=WAL;` (`timeout=10.0`) protected by a `threading.Lock()`, persisting `traces` and `jobs` tables indexed by `created_at DESC` / `updated_at DESC`. In `v2`, `_persist_investigation_package` writes `t1.png`, `t2.png`, `change_overlay.png`, and stripped `evidence_ledger.json` (`< 30 KB`, base64 strings replaced cleanly) alongside a SQLite trace summary, allowing `load_persisted_investigation` and PDF export after restarts.
3. **Actual source file / function:** `backend/app/services/db_service.py` (`DatabaseService`), `backend/app/evidence/pipeline.py` (`_persist_investigation_package`, `load_persisted_investigation`).
4. **Practical example:** `GET /api/v2/investigations/{trace_id}/report/pdf` still builds a complete multi-page PDF even after memory eviction by reading `outputs/{trace_id}/evidence_ledger.json` + PNGs from disk.
5. **What to demonstrate:** Open `outputs/` after a run to show `t1.png`, `t2.png`, `change_overlay.png`, and `evidence_ledger.json` saved per trace.

### Q39. What security guardrails protect the FastAPI server against malicious or oversized uploads?
1. **Simple explanation:** We lock down file types, max file size, path traversal in trace IDs, API request flooding (rate limiting), HTML injection in PDFs/reports, and browser framing headers.
2. **Technical explanation:**
   - **Extension & Size Gate (`validate_upload_files`):** Rejects `0-byte` payloads, `> 2` uploads, files exceeding `MAX_IMAGE_SIZE_MB`, and extensions outside `{.tif, .tiff, .png, .jpg, .jpeg, .webp}` with HTTP `400`.
   - **Rate Limiting (`check_rate_limit` middleware):** Sliding 60-second deque per client IP returning HTTP `429` above `settings.RATE_LIMIT_RPM`.
   - **Security Headers:** Sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, and `Referrer-Policy: strict-origin-when-cross-origin`.
   - **Path Traversal & XSS Safety:** `trace_service.validate_trace_id` sanitizes trace lookups before disk path `.resolve()`, and `report_generator.py` escapes strings via `xml.sax.saxutils.escape`.
3. **Actual source file / function:** `backend/app/validators.py` (`validate_upload_files`), `backend/app/main.py` (`security_and_rate_limit_middleware`), `backend/app/utils/report_generator.py`.
4. **Practical example:** Uploading `.exe` or `.svg` triggers HTTP `400`, and trace IDs containing `../` are rejected before hitting `outputs/`.
5. **What to demonstrate:** Point to `backend/app/validators.py` and `main.py` lines 99–114.

### Q40. How is the Scientific Dossier PDF generated, and does it ever use placeholder images?
1. **Simple explanation:** Clicking **Export Scientific Dossier (PDF)** takes the actual calculated investigation result—exact T1, T2, and change-overlay rasters plus all SHA-256 hashes, check statuses, math formulas, and limitations—and typesets a multi-section ReportLab PDF on the fly.
2. **Technical explanation:** `generate_evidence_investigation_pdf` (`report_generator.py:372`) ingests the verified `InvestigationPackage` dict and actual PNG byte buffers (`t1.png`, `t2.png`, `change_overlay.png`) generated by that run. Every paragraph is XML-escaped and formatted cleanly into structured tables: Summary & Verdict, Provenance & SHA-256, Visual Evidence triplet, Verification Checks `C1–C7`, Measurement Equation, Evidence Strength Breakdown, and Known Limitations.
3. **Actual source file / function:** `backend/app/utils/report_generator.py` (`generate_evidence_investigation_pdf`), `backend/app/main.py` (`/api/v2/investigations/{trace_id}/report/pdf`).
4. **Practical example:** Live browser QA downloaded `SatQuery_EvidenceDossier_inv-085dc45ebc.pdf` cleanly with HTTP `200`.
5. **What to demonstrate:** Click **Export Scientific Dossier (PDF)** on `/workbench` live and scroll through the generated tables & images.

### Q41. What automated tests protect this repository right now, and how do you run them?
1. **Simple explanation:** We have an automated `pytest` suite testing everything from GeoTIFF tag parsing and FFT shift traps to Copernicus chronological loading, API security checks, and PDF generation.
2. **Technical explanation:** Running `C:\Python314\python.exe -m pytest tests/ -v --tb=short` executes the full multi-module suite (`tests/test_evidence_pipeline.py`, `tests/test_load_pair_workflow.py`, plus core processing, agent routing, API, PDF, and security tests). Notice `test_evidence_pipeline.py` specifically verifies 4-band NIR spectral math, 2-band SAR metadata, FFT shift detection & rejection, NIR vs RGB proxy fidelity, cloud halo exclusion, and unreferenced PNG hectare blocking.
3. **Actual source file / function:** `tests/test_evidence_pipeline.py`, `tests/test_load_pair_workflow.py`, `tests/`.
4. **Practical example:** After all edits, our final verified run checks all tests cleanly with zero skipped/relaxed assertions (see final verified test count in `docs/KNOWN_LIMITATIONS.md` / session report).
5. **What to demonstrate:** Run `C:\Python314\python.exe -m pytest tests/test_evidence_pipeline.py -v` live if asked to prove tests execute cleanly.

### Q42. What is the biggest technical limitation today, and how would you scale SatQuery AI to 10,000+ daily users?
1. **Simple explanation:** Today everything runs in a single server process with local SQLite and 4-band optical COGs (missing `B11` SWIR and `SCL` cloud layer), and our `Evidence Strength` score is a rule-based index rather than a calibrated statistical probability. To scale globally, we'd add `B11/SCL` streaming, validate against public `Sen1Floods11` benchmarks, move heavy raster jobs to distributed workers, and swap SQLite for PostGIS + S3.
2. **Technical explanation:**
   - **Scientific Next Steps:** (1) Stream `B11` SWIR + `SCL` (20m) in `open_cog_client.py` for true Zha `NDBI` and official ESA shadow/cloud masks; (2) Benchmark against external hand-digitized datasets (**Sen1Floods11** / **Copernicus EMS** vectors) and fit isotonic calibration for true probability intervals; (3) Support full `rasterio.warp.reproject` cross-CRS grid resampling inside `align_scenes`.
   - **Infrastructure Scaling:** Replace single-process in-memory `SESSION_TRACES` & `sqlite3` `DatabaseService` with Redis/Celery worker pools auto-scaled per tile, PostgreSQL/PostGIS for spatial polygon indexing (`geojson_feature_collection`), and S3 object storage for cached multi-band COGs behind an nginx load balancer.
3. **Actual source file / function:** `docs/KNOWN_LIMITATIONS.md`, `backend/app/providers/open_cog_client.py`, `backend/app/services/db_service.py`.
4. **Practical example:** Right now `inv-085dc45ebc` completes `512×512` 4-band + 2-band SAR verification in `~2.0 s` on one CPU; sharding a `4096×4096` state-level watershed across 8 Celery workers preserves identical `~2 s` latency per `512×512` tile.
5. **What to demonstrate:** Point judges cleanly to `docs/KNOWN_LIMITATIONS.md` and `docs/VALIDATION_AND_EXPERIMENTS.md` to show deep architectural self-awareness.
