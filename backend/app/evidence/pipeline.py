"""
SatQuery AI v2 - Unified Evidence-First Investigation Pipeline
Executes the full reproducible DAG:
Input -> Validation -> Provenance -> Alignment -> Quality Gate ->
Spectral/SAR Processing -> Change Detection -> 7-Check Verification ->
Measurement -> Uncertainty -> Claim-to-Evidence Ledger -> Persistent Storage.
"""

import base64
import io
import json
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np
from PIL import Image

from backend.app.config import settings
from backend.app.evidence.schemas import (
    ExecutionStepRecord,
    InvestigationPackage,
    SceneProvenance,
)
from backend.app.evidence.provenance import build_scene_provenance
from backend.app.evidence.quality_gate import evaluate_quality_gate
from backend.app.evidence.change_verifier import verify_change_evidence
from backend.app.evidence.measurement import verify_spatial_measurement
from backend.app.evidence.uncertainty import assess_evidence_strength
from backend.app.evidence.ledger import (
    ALGORITHM_VERSION,
    extract_region_evidence_patches,
    build_claim_to_evidence_ledger,
)
from backend.app.processing.raster_loader import load_raster_scene
from backend.app.processing.alignment import align_scenes
from backend.app.processing.cloud_mask import compute_joint_cloud_mask
from backend.app.processing.indices import compute_spectral_indices
from backend.app.processing.change_detection import detect_surface_changes
from backend.app.processing.overlay_renderer import render_evidence_overlay
from backend.app.services.trace_service import trace_service


def _arr_to_b64_png(arr: np.ndarray) -> str:
    if arr.dtype != np.uint8:
        arr = np.clip(arr, 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")


def _sar_to_vis_rgb(arr: np.ndarray) -> np.ndarray:
    """Renders a uint8 RGB visualization of 1 or 2-channel SAR data."""
    band = arr[:, :, 0].astype(np.float32) if arr.ndim == 3 else arr.astype(np.float32)
    amp = np.clip(band / (10000.0 if arr.dtype == np.uint16 or float(band.max()) > 255.0 else 255.0), 1e-4, 1.0)
    db = 10.0 * np.log10(amp ** 2)
    p2, p98 = np.percentile(db, (2, 98))
    if p98 > p2:
        norm = np.clip((db - p2) / (p98 - p2) * 255.0, 0, 255).astype(np.uint8)
    else:
        norm = np.zeros_like(db, dtype=np.uint8)
    return np.stack([norm, norm, norm], axis=2)


def run_evidence_investigation(
    query: str,
    arr1: np.ndarray,
    arr2: np.ndarray,
    file1_bytes: Optional[bytes] = None,
    file2_bytes: Optional[bytes] = None,
    filename1: str = "t1.tif",
    filename2: str = "t2.tif",
    meta1: Optional[Dict[str, Any]] = None,
    meta2: Optional[Dict[str, Any]] = None,
    sar_pre: Optional[np.ndarray] = None,
    sar_post: Optional[np.ndarray] = None,
    sar_pre_bytes: Optional[bytes] = None,
    sar_post_bytes: Optional[bytes] = None,
    sar_meta_pre: Optional[Dict[str, Any]] = None,
    sar_meta_post: Optional[Dict[str, Any]] = None,
    use_case: str = "flood_and_surface_change_verification",
    aoi_crop: Optional[List[float]] = None,
) -> InvestigationPackage:
    """
    Executes the complete deterministic Evidence-First Investigation Pipeline.
    """
    t_total_start = time.perf_counter()
    trace_id = f"inv-{uuid.uuid4().hex[:10]}"
    steps: List[ExecutionStepRecord] = []

    # Optional AOI crop [xmin_norm, ymin_norm, xmax_norm, ymax_norm]
    if aoi_crop and len(aoi_crop) == 4:
        x0n, y0n, x1n, y1n = [max(0.0, min(1.0, float(v))) for v in aoi_crop]
        if x1n > x0n + 0.02 and y1n > y0n + 0.02:
            def _crop(a: np.ndarray) -> np.ndarray:
                hh, ww = a.shape[:2]
                return a[int(y0n * hh):int(y1n * hh), int(x0n * ww):int(x1n * ww)]
            arr1 = _crop(arr1)
            arr2 = _crop(arr2)
            if sar_pre is not None:
                sar_pre = _crop(sar_pre)
            if sar_post is not None:
                sar_post = _crop(sar_post)

    # Step 1: Input & Validation
    t0 = time.perf_counter()
    if arr1 is None or arr2 is None or arr1.size == 0 or arr2.size == 0:
        raise ValueError("Both T1 (baseline) and T2 (follow-up) satellite rasters are required.")
    steps.append(ExecutionStepRecord(
        step_order=1,
        step_name="Input Validation",
        status="COMPLETED",
        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        inputs_summary=f"T1={filename1} {list(arr1.shape)}, T2={filename2} {list(arr2.shape)}",
        outputs_summary="Non-empty multi-temporal arrays verified"
    ))

    # Step 2: Data Provenance Extraction
    t0 = time.perf_counter()
    prov1 = build_scene_provenance("T1_BASELINE", file1_bytes, arr1, filename=filename1, declared_meta=meta1)
    prov2 = build_scene_provenance("T2_FOLLOWUP", file2_bytes, arr2, filename=filename2, declared_meta=meta2)
    provs: List[SceneProvenance] = [prov1, prov2]
    sar_provs: List[SceneProvenance] = []
    if sar_pre is not None and sar_post is not None:
        sp1 = build_scene_provenance("SAR_PRE", sar_pre_bytes, sar_pre, filename="sar_pre.tif", declared_meta=sar_meta_pre)
        sp2 = build_scene_provenance("SAR_POST", sar_post_bytes, sar_post, filename="sar_post.tif", declared_meta=sar_meta_post)
        provs.extend([sp1, sp2])
        sar_provs = [sp1, sp2]
    steps.append(ExecutionStepRecord(
        step_order=2,
        step_name="Metadata & SHA-256 Provenance",
        status="COMPLETED" if not (prov1.missing_metadata_fields and prov2.missing_metadata_fields) else "WARNING",
        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        inputs_summary=f"{len(provs)} scene header(s) + binary digests",
        outputs_summary=f"T1 SHA256:{prov1.sha256_checksum[:10]}..., CRS={prov2.crs or 'None'}, NIR={prov2.has_true_nir}"
    ))

    # Step 3: Raster Loading & Sub-Pixel FFT Alignment
    t0 = time.perf_counter()
    gsd_val = prov2.spatial_resolution_m or prov1.spatial_resolution_m or 10.0
    crs_val = prov2.crs or prov1.crs or "Unreferenced"
    sc1 = load_raster_scene(arr1, filename=filename1, bbox=prov1.bbox, resolution_m=gsd_val, crs=crs_val)
    sc2 = load_raster_scene(arr2, filename=filename2, bbox=prov2.bbox, resolution_m=gsd_val, crs=crs_val)
    aligned = align_scenes(sc1, sc2)
    steps.append(ExecutionStepRecord(
        step_order=3,
        step_name="Spatial Grid & FFT Co-Registration",
        status="COMPLETED" if aligned.registration_quality != "poor" else "WARNING",
        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        inputs_summary=f"T1={sc1.width}x{sc1.height} ({sc1.num_channels}ch), T2={sc2.width}x{sc2.height} ({sc2.num_channels}ch)",
        outputs_summary=f"Grid={aligned.aligned_width}x{aligned.aligned_height}, FFT shift=({aligned.dx_px}, {aligned.dy_px})px, corrected={aligned.shift_corrected}"
    ))

    # Step 4: Cloud & Invalid-Pixel Masking + Quality Gate
    t0 = time.perf_counter()
    cloud_res = compute_joint_cloud_mask(aligned.scene1, aligned.scene2)
    quality_gate = evaluate_quality_gate(prov1, prov2, aligned, cloud_res, arr1, arr2)
    steps.append(ExecutionStepRecord(
        step_order=4,
        step_name="Quality & Suitability Gate",
        status="BLOCKED" if quality_gate.suitability == "UNSUITABLE" else ("WARNING" if quality_gate.warnings else "COMPLETED"),
        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        inputs_summary="8 geospatial, radiometric, temporal & cloud checks",
        outputs_summary=f"Suitability={quality_gate.suitability}, valid={quality_gate.valid_pixel_pct:.1f}%, cloud={quality_gate.cloud_masked_pct:.1f}%"
    ))

    # Step 5: Spectral Indices & Bi-Temporal Change Detection
    t0 = time.perf_counter()
    idx1 = compute_spectral_indices(aligned.scene1)
    idx2 = compute_spectral_indices(aligned.scene2)
    change_res = detect_surface_changes(
        aligned.scene1, aligned.scene2, idx1, idx2, valid_mask=cloud_res.valid_mask
    )
    steps.append(ExecutionStepRecord(
        step_order=5,
        step_name="Spectral Processing & Change Detection",
        status="COMPLETED" if idx2.has_true_nir else "WARNING",
        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        inputs_summary=idx2.index_methodology,
        outputs_summary=f"Changed px={int(np.sum((change_res.classified_mask != 0) & (change_res.classified_mask != 255))):,}, ΔNDWI mean={float(np.mean(change_res.delta_ndwi)):+.4f}"
    ))

    # Step 6: 7-Check Change Verification (+ Optional Sentinel-1 SAR Corroboration)
    t0 = time.perf_counter()
    verification, sar_delta_db_map = verify_change_evidence(
        alignment=aligned,
        cloud_res=cloud_res,
        indices1=idx1,
        indices2=idx2,
        change_res=change_res,
        sar_pre=sar_pre,
        sar_post=sar_post,
    )
    steps.append(ExecutionStepRecord(
        step_order=6,
        step_name="7-Check Evidence Verification & SAR Corroboration",
        status="COMPLETED" if verification.checks_failed_count == 0 else "WARNING",
        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        inputs_summary=f"7 verification rules, SAR={'Attached' if sar_provs else 'Single-sensor'}",
        outputs_summary=f"Verdict='{verification.verdict}' ({verification.checks_passed_count} PASS, {verification.checks_warn_count} WARN, {verification.checks_failed_count} FAIL); SAR={verification.sar_corroboration_status}"
    ))

    # Step 7: Verified Geospatial Area Measurement
    t0 = time.perf_counter()
    measurement = verify_spatial_measurement(prov2, change_res)
    steps.append(ExecutionStepRecord(
        step_order=7,
        step_name="Geospatial Area Measurement",
        status="COMPLETED" if measurement.area_reported else "WARNING",
        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        inputs_summary=f"CRS={measurement.crs}, Georef={measurement.is_georeferenced}",
        outputs_summary=measurement.formula_expression
    ))

    # Step 8: Transparent Uncertainty & Evidence Strength Assessment
    t0 = time.perf_counter()
    uncertainty = assess_evidence_strength(prov1, prov2, quality_gate, verification)
    steps.append(ExecutionStepRecord(
        step_order=8,
        step_name="Evidence Strength & Uncertainty Assessment",
        status="COMPLETED",
        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        inputs_summary="5 deterministic quality/physics/corroboration factors",
        outputs_summary=f"Evidence Strength={uncertainty.evidence_strength_score}/100 ({uncertainty.evidence_tier}; non-probabilistic)"
    ))

    # Step 9: Visual Overlays, Region Patches, Optional Neural Context & Ledger Construction
    t0 = time.perf_counter()
    rendered = render_evidence_overlay(
        aligned.scene2.true_color,
        change_res,
        alpha=0.55,
        add_decorations=False,
        resolution_m=measurement.resolution_m or 10.0,
    )

    regions, geojson_fc = extract_region_evidence_patches(
        alignment=aligned,
        indices1=idx1,
        indices2=idx2,
        change_res=change_res,
        measurement=measurement,
        prov2=prov2,
        sar_delta_db_map=sar_delta_db_map,
    )

    # Optional auxiliary CORINE neural adapter context (strictly labeled as model prediction)
    adapter_preds: Dict[str, Any] = {}
    try:
        from backend.app.models.adaptation.adapter import get_adapted_model
        adapter = get_adapted_model()
        opt_pred = adapter.predict_land_cover(aligned.scene2.true_color, sar_post)
        adapter_preds = {
            "model_name": "MultimodalRSAdapter (CORINE-19 Dual-Stream CNN)",
            "top_classes": opt_pred.get("top_classes", []),
            "disclosure": "Auxiliary neural classification trained on synthetic/small adaptation patches; NOT used for area or verification verdicts.",
        }
    except Exception:
        adapter_preds = {"model_name": "MultimodalRSAdapter", "status": "unavailable"}

    t1_b64 = _arr_to_b64_png(aligned.scene1.true_color)
    t2_b64 = _arr_to_b64_png(aligned.scene2.true_color)
    visuals: Dict[str, Optional[str]] = {
        "t1_true_color_b64": t1_b64,
        "t2_true_color_b64": t2_b64,
        "change_overlay_b64": rendered.rgba_base64,
        "blended_overlay_b64": rendered.overlay_base64,
        "sar_pre_b64": _arr_to_b64_png(_sar_to_vis_rgb(sar_pre)) if sar_pre is not None else None,
        "sar_post_b64": _arr_to_b64_png(_sar_to_vis_rgb(sar_post)) if sar_post is not None else None,
    }

    ledger = build_claim_to_evidence_ledger(
        trace_id=trace_id,
        query=query,
        prov1=prov1,
        prov2=prov2,
        quality_gate=quality_gate,
        verification=verification,
        measurement=measurement,
        uncertainty=uncertainty,
        regions=regions,
        geojson_fc=geojson_fc,
        supporting_overlays={
            "overlay_rgba": rendered.rgba_base64,
            "blended_overlay": rendered.overlay_base64,
        },
        sar_provs=sar_provs or None,
        adapter_predictions=adapter_preds,
    )
    steps.append(ExecutionStepRecord(
        step_order=9,
        step_name="Claim-to-Evidence Ledger & Persistence",
        status="COMPLETED",
        duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        inputs_summary=f"{len(regions)} spatial evidence regions extracted",
        outputs_summary=f"Ledger SHA256:{ledger.sha256_evidence_hash[:12]}..."
    ))

    total_ms = round((time.perf_counter() - t_total_start) * 1000.0, 2)
    status_str = "unsuitable_warning" if quality_gate.suitability == "UNSUITABLE" else "completed"

    pkg = InvestigationPackage(
        trace_id=trace_id,
        status=status_str,
        use_case=use_case,
        query=query,
        provenance=provs,
        quality_gate=quality_gate,
        verification=verification,
        measurement=measurement,
        uncertainty=uncertainty,
        claim_ledger=ledger,
        visuals=visuals,
        execution_steps=steps,
        total_duration_ms=total_ms,
        reproducibility={
            "algorithm_version": ALGORITHM_VERSION,
            "thresholds": {
                "water_increase_ndwi": 0.10,
                "minimum_spectral_diff": 0.045,
                "minimum_mapping_unit_px": 9,
                "max_cloud_halo_pct": 35.0,
                "max_misreg_edge_overlap_pct": 72.0,
            },
            "inputs_sha256": {p.role: p.sha256_checksum for p in provs},
        },
        report_download_url=f"/api/v2/investigations/{trace_id}/report/pdf",
    )

    # Persist investigation package to disk & SQLite so it survives restarts
    _persist_investigation_package(pkg, aligned.scene1.true_color, aligned.scene2.true_color, rendered.blended_image)
    return pkg


def _persist_investigation_package(
    pkg: InvestigationPackage,
    t1_rgb: np.ndarray,
    t2_rgb: np.ndarray,
    blended_rgb: np.ndarray,
) -> None:
    out_dir = settings.ROOT_DIR / "outputs" / pkg.trace_id
    out_dir.mkdir(parents=True, exist_ok=True)
    Image.fromarray(t1_rgb).save(out_dir / "t1.png", format="PNG")
    Image.fromarray(t2_rgb).save(out_dir / "t2.png", format="PNG")
    Image.fromarray(blended_rgb).save(out_dir / "change_overlay.png", format="PNG")

    # Strip large inline base64 strings from persisted JSON to keep artifacts lightweight (<30 KB)
    pkg_dict = pkg.model_dump()
    if isinstance(pkg_dict.get("visuals"), dict):
        pkg_dict["visuals"] = {k: ("<persisted_png>" if v else None) for k, v in pkg_dict["visuals"].items()}
    if isinstance(pkg_dict.get("claim_ledger"), dict):
        pkg_dict["claim_ledger"]["supporting_overlays"] = {}
        for reg in pkg_dict["claim_ledger"].get("regions", []):
            for pk in ("t1_patch_b64", "t2_patch_b64", "diff_patch_b64", "index_patch_b64"):
                if pk in reg and reg[pk]:
                    reg[pk] = None

    with open(out_dir / "evidence_ledger.json", "w", encoding="utf-8") as f:
        json.dump(pkg_dict, f, indent=2)

    # Also store compact record in SQLite trace_service for trace listing & auditability
    trace_payload = {
        "trace_id": pkg.trace_id,
        "timestamp": pkg.claim_ledger.execution_timestamp_utc,
        "detected_task": "evidence_investigation_v2",
        "router_reasoning": pkg.use_case,
        "input_configuration": f"{len(pkg.provenance)} scene(s) [verdict={pkg.verification.verdict}]",
        "tools_executed": [
            {
                "tool_name": s.step_name,
                "task_type": "evidence_stage",
                "model_checkpoint": ALGORITHM_VERSION,
                "parameters": {"status": s.status, "outputs": s.outputs_summary},
                "execution_time_ms": s.duration_ms,
                "confidence": round(pkg.uncertainty.evidence_strength_score / 100.0, 3),
            }
            for s in pkg.execution_steps
        ],
        "total_execution_time_ms": pkg.total_duration_ms,
        "data_source_label": ", ".join(filter(None, {p.mission or p.provider for p in pkg.provenance})) or "Uploaded Imagery",
        "integrity_hash": pkg.claim_ledger.sha256_evidence_hash,
    }
    trace_service.save_trace(pkg.trace_id, trace_payload)


def load_persisted_investigation(trace_id: str) -> Optional[Dict[str, Any]]:
    tid = trace_service.validate_trace_id(trace_id)
    out_dir = (settings.ROOT_DIR / "outputs" / tid).resolve()
    ledger_path = out_dir / "evidence_ledger.json"
    if ledger_path.exists():
        return json.loads(ledger_path.read_text(encoding="utf-8"))
    return None
