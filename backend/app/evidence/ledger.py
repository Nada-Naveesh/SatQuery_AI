"""
SatQuery AI v2 - Claim-to-Evidence Ledger & Region Patch Extractor
Constructs inspectable per-region patches (T1, T2, Difference, Index/SAR) and
produces a tamper-evident ledger separating observations, math, models, and narrative.
"""

import base64
import hashlib
import io
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from PIL import Image
from scipy import ndimage

from backend.app.evidence.schemas import (
    SceneProvenance,
    QualityGateReport,
    ChangeVerificationReport,
    MeasurementVerification,
    EvidenceStrengthAssessment,
    DetectedRegionEvidence,
    ClaimEvidenceRecord,
)
from backend.app.processing.alignment import AlignmentResult
from backend.app.processing.indices import SpectralIndices
from backend.app.processing.change_detection import (
    ChangeClassificationResult,
    CLASS_NEW_BUILTUP,
    CLASS_VEG_INCREASE,
    CLASS_VEG_DECREASE,
    CLASS_WATER_INCREASE,
    CLASS_WATER_DECREASE,
)

ALGORITHM_VERSION = "satquery-evidence-v2.0.0"


def _arr_to_b64_png(arr: np.ndarray) -> str:
    if arr.dtype != np.uint8:
        arr = np.clip(arr, 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")


def _pixel_box_to_wgs84(
    bbox_px: List[int],
    w: int,
    h: int,
    scene_bbox: Optional[List[float]],
) -> Optional[List[float]]:
    if not scene_bbox or len(scene_bbox) != 4 or w <= 0 or h <= 0:
        return None
    # scene_bbox expected [min_lat, min_lon, max_lat, max_lon] from extract_raster_metadata
    a, b, c, d = [float(v) for v in scene_bbox]
    # Guard against lon-first [min_lon, min_lat, max_lon, max_lat]
    if abs(a) > 90 or (a > 60 and c > 60 and b < 40 and d < 40):
        min_lon, min_lat, max_lon, max_lat = a, b, c, d
    else:
        min_lat, min_lon, max_lat, max_lon = a, b, c, d

    xmin, ymin, xmax, ymax = bbox_px
    r_min_lon = min_lon + (xmin / w) * (max_lon - min_lon)
    r_max_lon = min_lon + (xmax / w) * (max_lon - min_lon)
    r_max_lat = max_lat - (ymin / h) * (max_lat - min_lat)
    r_min_lat = max_lat - (ymax / h) * (max_lat - min_lat)
    return [round(r_min_lat, 5), round(r_min_lon, 5), round(r_max_lat, 5), round(r_max_lon, 5)]


def extract_region_evidence_patches(
    alignment: AlignmentResult,
    indices1: SpectralIndices,
    indices2: SpectralIndices,
    change_res: ChangeClassificationResult,
    measurement: MeasurementVerification,
    prov2: SceneProvenance,
    sar_delta_db_map: Optional[np.ndarray] = None,
    max_regions: int = 6,
) -> Tuple[List[DetectedRegionEvidence], Dict[str, Any]]:
    """
    Extracts top contiguous spatial regions across detected classes with cropped
    T1/T2/Diff/Index patches and GeoJSON polygons.
    """
    h, w = change_res.classified_mask.shape
    t1_rgb = alignment.scene1.true_color
    t2_rgb = alignment.scene2.true_color
    area_per_px_ha = (measurement.area_per_pixel_m2 / 10000.0) if measurement.area_per_pixel_m2 else None

    class_specs = [
        ("water_increase", "Flood / Water Expansion", change_res.water_increase_mask),
        ("new_builtup", "Built-up / Impervious Surface", change_res.builtup_mask),
        ("vegetation_decrease", "Vegetation Decline / Clearing", change_res.veg_decrease_mask),
        ("vegetation_increase", "Vegetation Growth / Greening", change_res.veg_increase_mask),
        ("water_decrease", "Water Surface Contraction", change_res.water_decrease_mask),
    ]

    candidates = []
    for cat_key, cat_label, mask in class_specs:
        if not np.any(mask):
            continue
        labeled, _ = ndimage.label(mask, structure=np.ones((3, 3), dtype=bool))
        slices = ndimage.find_objects(labeled)
        for cid, loc in enumerate(slices, start=1):
            if loc is None:
                continue
            sy, sx = loc
            px_cnt = int(np.sum(labeled[sy, sx] == cid))
            if px_cnt < 15:
                continue
            candidates.append((px_cnt, cat_key, cat_label, sy, sx, labeled == cid))

    candidates.sort(key=lambda x: x[0], reverse=True)
    regions: List[DetectedRegionEvidence] = []
    geojson_features: List[Dict[str, Any]] = []

    for idx, (px_cnt, cat_key, cat_label, sy, sx, comp_mask) in enumerate(candidates[:max_regions], start=1):
        pad = 12
        y0 = max(0, sy.start - pad)
        y1 = min(h, sy.stop + pad)
        x0 = max(0, sx.start - pad)
        x1 = min(w, sx.stop + pad)

        t1_patch = t1_rgb[y0:y1, x0:x1]
        t2_patch = t2_rgb[y0:y1, x0:x1]

        # Heat-mapped spectral difference patch
        diff_sub = np.clip(change_res.spectral_diff[y0:y1, x0:x1] * 4.0, 0.0, 1.0)
        diff_vis = np.zeros((y1 - y0, x1 - x0, 3), dtype=np.uint8)
        diff_vis[:, :, 0] = (diff_sub * 255).astype(np.uint8)
        diff_vis[:, :, 1] = ((1.0 - np.abs(diff_sub - 0.5) * 2.0) * 160).astype(np.uint8)
        diff_vis[:, :, 2] = ((1.0 - diff_sub) * 120).astype(np.uint8)

        # Index delta visualization patch (blue=water gain, red=loss, green=veg gain)
        d_ndwi_sub = np.clip(change_res.delta_ndwi[y0:y1, x0:x1] * 2.5, -1.0, 1.0)
        idx_vis = np.zeros((y1 - y0, x1 - x0, 3), dtype=np.uint8)
        idx_vis[:, :, 2] = np.clip(d_ndwi_sub * 255, 0, 255).astype(np.uint8)  # Blue for +ΔNDWI
        idx_vis[:, :, 0] = np.clip(-d_ndwi_sub * 255, 0, 255).astype(np.uint8)  # Red for -ΔNDWI
        idx_vis[:, :, 1] = np.clip(change_res.delta_ndvi[y0:y1, x0:x1] * 255, 0, 255).astype(np.uint8)

        bbox_px = [int(sx.start), int(sy.start), int(sx.stop), int(sy.stop)]
        poly_px = [
            [bbox_px[0], bbox_px[1]],
            [bbox_px[2], bbox_px[1]],
            [bbox_px[2], bbox_px[3]],
            [bbox_px[0], bbox_px[3]],
            [bbox_px[0], bbox_px[1]],
        ]

        bbox_wgs = _pixel_box_to_wgs84(bbox_px, w, h, prov2.bbox)
        poly_wgs = None
        if bbox_wgs:
            min_lat, min_lon, max_lat, max_lon = bbox_wgs
            poly_wgs = [
                [min_lon, min_lat],
                [max_lon, min_lat],
                [max_lon, max_lat],
                [min_lon, max_lat],
                [min_lon, min_lat],
            ]

        mean_d_ndwi = round(float(np.mean(change_res.delta_ndwi[comp_mask])), 4)
        mean_d_ndvi = round(float(np.mean(change_res.delta_ndvi[comp_mask])), 4)
        mean_diff = round(float(np.mean(change_res.spectral_diff[comp_mask])), 4)
        mean_sar_db = round(float(np.mean(sar_delta_db_map[comp_mask])), 2) if sar_delta_db_map is not None else None
        area_ha = round(px_cnt * area_per_px_ha, 2) if area_per_px_ha is not None else None

        reg_id = f"REG-{idx:02d}"
        regions.append(DetectedRegionEvidence(
            region_id=reg_id,
            category=cat_key,
            label=f"{cat_label} #{idx}",
            pixel_count=px_cnt,
            area_ha=area_ha,
            bbox_pixels=bbox_px,
            bbox_wgs84=bbox_wgs,
            polygon_pixels=poly_px,
            polygon_wgs84=poly_wgs,
            mean_delta_ndwi=mean_d_ndwi,
            mean_delta_ndvi=mean_d_ndvi,
            mean_spectral_diff=mean_diff,
            mean_sar_delta_db=mean_sar_db,
            t1_patch_b64=_arr_to_b64_png(t1_patch),
            t2_patch_b64=_arr_to_b64_png(t2_patch),
            diff_patch_b64=_arr_to_b64_png(diff_vis),
            index_patch_b64=_arr_to_b64_png(idx_vis),
        ))

        if poly_wgs:
            geojson_features.append({
                "type": "Feature",
                "properties": {
                    "region_id": reg_id,
                    "label": f"{cat_label} #{idx}",
                    "category": cat_key,
                    "pixel_count": px_cnt,
                    "area_ha": area_ha,
                    "mean_delta_ndwi": mean_d_ndwi,
                    "mean_sar_delta_db": mean_sar_db,
                },
                "geometry": {"type": "Polygon", "coordinates": [poly_wgs]},
            })

    geojson_fc = {
        "type": "FeatureCollection",
        "coordinate_space": "WGS84" if geojson_features else "pixel_only",
        "features": geojson_features,
    }
    return regions, geojson_fc


def build_claim_to_evidence_ledger(
    trace_id: str,
    query: str,
    prov1: SceneProvenance,
    prov2: SceneProvenance,
    quality_gate: QualityGateReport,
    verification: ChangeVerificationReport,
    measurement: MeasurementVerification,
    uncertainty: EvidenceStrengthAssessment,
    regions: List[DetectedRegionEvidence],
    geojson_fc: Dict[str, Any],
    supporting_overlays: Dict[str, Optional[str]],
    sar_provs: Optional[List[SceneProvenance]] = None,
    adapter_predictions: Optional[Dict[str, Any]] = None,
) -> ClaimEvidenceRecord:
    """
    Assembles a tamper-evident Claim-to-Evidence Ledger separating:
    1. Source Observations (sensors, scene IDs, dates, SHA-256, bands)
    2. Calculated Measurements (pixel counts, formulas, ΔNDWI/ΔNDVI/Δσ0)
    3. Model Predictions (optional neural CORINE land-cover adapter outputs)
    4. AI Explanations (plain-language synthesis grounded strictly in items 1-3)
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    claim_id = f"CLM-{trace_id}"

    # Construct primary claim statement strictly from deterministic verdict & measurements
    prim_cls_readable = measurement.primary_class.replace("_", " ")
    if verification.verdict == "No supported change detected":
        claim_statement = "No significant surface change supported above detection and verification thresholds."
    elif measurement.area_reported and measurement.primary_class_area_ha is not None:
        claim_statement = (
            f"{verification.verdict}: {prim_cls_readable} across {measurement.primary_class_area_ha:.2f} ha "
            f"({measurement.total_changed_area_ha:.2f} ha total changed across {measurement.pixel_count:,} px)."
        )
    else:
        claim_statement = (
            f"{verification.verdict}: {prim_cls_readable} across {measurement.primary_class_pixel_count:,} px "
            f"({measurement.pixel_count:,} total changed px; hectare area blocked without georeferencing)."
        )

    source_observations: Dict[str, Any] = {
        "t1_scene_id": prov1.scene_id,
        "t1_date": prov1.acquisition_datetime,
        "t1_sensor": prov1.sensor or prov1.mission,
        "t1_bands": prov1.bands,
        "t1_sha256": prov1.sha256_checksum,
        "t2_scene_id": prov2.scene_id,
        "t2_date": prov2.acquisition_datetime,
        "t2_sensor": prov2.sensor or prov2.mission,
        "t2_bands": prov2.bands,
        "t2_sha256": prov2.sha256_checksum,
        "crs": prov2.crs,
        "spatial_resolution_m": prov2.spatial_resolution_m,
    }
    if sar_provs:
        source_observations["corroboration_sar_scenes"] = [
            {
                "role": sp.role,
                "scene_id": sp.scene_id,
                "date": sp.acquisition_datetime,
                "sensor": sp.sensor,
                "sha256": sp.sha256_checksum,
            }
            for sp in sar_provs
        ]

    calculated_measurements: Dict[str, Any] = {
        "pixel_count": measurement.pixel_count,
        "valid_pixel_count": measurement.valid_pixel_count,
        "area_per_pixel_m2": measurement.area_per_pixel_m2,
        "total_changed_area_ha": measurement.total_changed_area_ha,
        "primary_class": measurement.primary_class,
        "primary_class_area_ha": measurement.primary_class_area_ha,
        "class_pixel_counts": measurement.class_pixel_counts,
        "class_areas_ha": measurement.class_areas_ha,
        "formula": measurement.formula_expression,
        "alignment_shift_px": quality_gate.alignment_shift_px,
        "cloud_masked_pct": quality_gate.cloud_masked_pct,
        "sar_corroboration_status": verification.sar_corroboration_status,
        "sar_corroboration_summary": verification.sar_corroboration_summary,
    }

    model_predictions = adapter_predictions or {
        "note": "Primary verification and area calculations rely on deterministic spectral/SAR physics rather than black-box ML.",
        "neural_corine_adapter": "Not invoked or optional auxiliary context only",
    }

    # Generate grounded narrative explanation (never inventing numbers)
    sar_clause = (
        f" Cross-sensor check: {verification.sar_corroboration_summary}"
    )
    ai_explanation = (
        f"Investigation verdict: {verification.verdict} (Evidence Strength: {uncertainty.evidence_strength_score}/100, "
        f"explicitly non-probabilistic). {verification.verdict_rationale} "
        f"Measurement basis: {measurement.formula_expression}.{sar_clause} "
        f"Possible alternative explanations to check: {'; '.join(verification.alternative_explanations)}"
    )

    hash_payload = {
        "claim_id": claim_id,
        "claim_statement": claim_statement,
        "verdict": verification.verdict,
        "algorithm_version": ALGORITHM_VERSION,
        "source_observations": source_observations,
        "calculated_measurements": calculated_measurements,
        "checks": [c.model_dump() for c in verification.checks],
    }
    sha_hash = hashlib.sha256(json.dumps(hash_payload, sort_keys=True).encode("utf-8")).hexdigest()

    aoi_coords = None
    if prov2.bbox:
        aoi_coords = {"bbox": prov2.bbox, "crs": prov2.crs}

    return ClaimEvidenceRecord(
        claim_id=claim_id,
        claim_statement=claim_statement,
        verdict=verification.verdict,
        algorithm_version=ALGORITHM_VERSION,
        execution_timestamp_utc=now_iso,
        aoi_coordinates=aoi_coords,
        source_observations=source_observations,
        calculated_measurements=calculated_measurements,
        model_predictions=model_predictions,
        ai_explanation=ai_explanation,
        quality_warnings=quality_gate.warnings,
        supporting_overlays=supporting_overlays,
        regions=regions,
        geojson_feature_collection=geojson_fc,
        sha256_evidence_hash=sha_hash,
    )
