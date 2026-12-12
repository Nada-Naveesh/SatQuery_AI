"""
SatQuery AI v2 - Geospatial Measurement Verification Engine
Computes pixel-level -> m² -> hectare area derivations with explicit formulas,
CRS disclosure, and strict refusal to fabricate hectares on unreferenced imagery.
"""

import numpy as np

from backend.app.evidence.schemas import SceneProvenance, MeasurementVerification
from backend.app.processing.change_detection import (
    ChangeClassificationResult,
    CLASS_NEW_BUILTUP,
    CLASS_VEG_INCREASE,
    CLASS_VEG_DECREASE,
    CLASS_WATER_INCREASE,
    CLASS_WATER_DECREASE,
    CLASS_CLOUD_INVALID,
)


def verify_spatial_measurement(
    prov2: SceneProvenance,
    change_res: ChangeClassificationResult,
) -> MeasurementVerification:
    """
    Produces transparent geospatial area measurements with exact mathematical derivation.
    Blocks hectare reporting whenever genuine geospatial resolution metadata is unavailable.
    """
    mask = change_res.classified_mask
    total_pixels = int(mask.size)

    px_counts = {
        "new_builtup": int(np.sum(mask == CLASS_NEW_BUILTUP)),
        "vegetation_increase": int(np.sum(mask == CLASS_VEG_INCREASE)),
        "vegetation_decrease": int(np.sum(mask == CLASS_VEG_DECREASE)),
        "water_increase": int(np.sum(mask == CLASS_WATER_INCREASE)),
        "water_decrease": int(np.sum(mask == CLASS_WATER_DECREASE)),
    }
    cloud_px = int(np.sum(mask == CLASS_CLOUD_INVALID))
    valid_px = total_pixels - cloud_px
    changed_px = sum(px_counts.values())

    # Identify dominant change class
    primary_class = max(px_counts.items(), key=lambda kv: kv[1])[0] if changed_px > 0 else "none"
    primary_px = px_counts.get(primary_class, 0)

    is_georef = bool(prov2.is_georeferenced)
    px_w = prov2.pixel_width_m
    px_h = prov2.pixel_height_m
    res_m = prov2.spatial_resolution_m

    if not is_georef or (not px_w and not res_m):
        return MeasurementVerification(
            is_georeferenced=False,
            area_reported=False,
            primary_class=primary_class,
            pixel_count=changed_px,
            valid_pixel_count=valid_px,
            total_pixels=total_pixels,
            resolution_m=None,
            pixel_width_m=None,
            pixel_height_m=None,
            area_per_pixel_m2=None,
            total_changed_area_m2=None,
            total_changed_area_ha=None,
            primary_class_pixel_count=primary_px,
            primary_class_area_m2=None,
            primary_class_area_ha=None,
            class_pixel_counts=px_counts,
            class_areas_ha={k: None for k in px_counts},
            unit="pixels",
            crs=prov2.crs or "Unreferenced Pixel Coordinates",
            calculation_method="Pixel Count Only (Hectares Blocked)",
            formula_expression=f"Changed = {changed_px:,} px / {valid_px:,} valid px ({(changed_px / max(1, valid_px))*100:.2f}%). Metric area blocked: no GeoTIFF CRS/pixel scale.",
            assumptions=[
                "Uploaded raster lacks GeoTIFF ModelPixelScaleTag (33550) or ModelTransformationTag (34264).",
                "Reporting hectares from an unreferenced PNG/JPEG without verified GSD is prohibited.",
            ],
            blocked_reason="No reliable geospatial resolution or CRS metadata in input image.",
        )

    eff_w = float(px_w or res_m)
    eff_h = float(px_h or res_m)
    area_per_px_m2 = round(eff_w * eff_h, 4)

    total_m2 = round(changed_px * area_per_px_m2, 2)
    total_ha = round(total_m2 / 10000.0, 2)
    primary_m2 = round(primary_px * area_per_px_m2, 2)
    primary_ha = round(primary_m2 / 10000.0, 2)
    class_areas_ha = {k: round((v * area_per_px_m2) / 10000.0, 2) for k, v in px_counts.items()}

    crs_str = prov2.crs or "EPSG:4326"
    if "4326" in crs_str or "4269" in crs_str:
        method = "WGS84 Geographic Degree-to-Meter Geodesic Scale (cos(lat) meridian adjustment)"
    else:
        method = f"Projected Metric CRS ({crs_str}) Affine Pixel Scale"

    formula = (
        f"{changed_px:,} changed px × ({eff_w:.2f} m × {eff_h:.2f} m = {area_per_px_m2:.2f} m²/px) "
        f"= {total_m2:,.2f} m² ÷ 10,000 = {total_ha:,.2f} ha"
    )

    assumptions = [
        f"Pixel scale derived directly from GeoTIFF raster transform/bounds ({eff_w:.2f} m × {eff_h:.2f} m).",
        "Resampled grid cells assume uniform ground footprint within the AOI bounding box.",
        "Minimum Mapping Unit (MMU) morphological filter (>= 9 px) excludes sub-cluster speckle.",
    ]

    return MeasurementVerification(
        is_georeferenced=True,
        area_reported=True,
        primary_class=primary_class,
        pixel_count=changed_px,
        valid_pixel_count=valid_px,
        total_pixels=total_pixels,
        resolution_m=round(float(res_m or eff_w), 2),
        pixel_width_m=round(eff_w, 2),
        pixel_height_m=round(eff_h, 2),
        area_per_pixel_m2=area_per_px_m2,
        total_changed_area_m2=total_m2,
        total_changed_area_ha=total_ha,
        primary_class_pixel_count=primary_px,
        primary_class_area_m2=primary_m2,
        primary_class_area_ha=primary_ha,
        class_pixel_counts=px_counts,
        class_areas_ha=class_areas_ha,
        unit="hectares (ha)",
        crs=crs_str,
        calculation_method=method,
        formula_expression=formula,
        assumptions=assumptions,
        blocked_reason=None,
    )
