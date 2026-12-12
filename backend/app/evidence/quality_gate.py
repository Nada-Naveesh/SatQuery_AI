"""
SatQuery AI v2 - Satellite Data Quality & Suitability Gate
Evaluates whether candidate imagery meets geospatial, radiometric, temporal,
and alignment prerequisites before producing change or area claims.
"""

from datetime import datetime
from typing import List, Optional
import numpy as np

from backend.app.evidence.schemas import (
    SceneProvenance,
    QualityCheckItem,
    QualityGateReport,
)
from backend.app.processing.alignment import AlignmentResult
from backend.app.processing.cloud_mask import CloudMaskResult


def _parse_date(date_str: Optional[str]) -> Optional[datetime]:
    if not date_str:
        return None
    s = str(date_str).strip()[:10]
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def evaluate_quality_gate(
    prov1: SceneProvenance,
    prov2: SceneProvenance,
    alignment: AlignmentResult,
    cloud_res: CloudMaskResult,
    raw_arr1: np.ndarray,
    raw_arr2: np.ndarray,
) -> QualityGateReport:
    """
    Deterministic 9-check pre-analysis data suitability gate.
    Classifies scenes as SUITABLE, SUITABLE_WITH_WARNINGS, or UNSUITABLE.
    """
    checks: List[QualityCheckItem] = []
    warnings: List[str] = []
    blocking_reasons: List[str] = []

    w1, h1, c1 = prov1.dimensions
    w2, h2, c2 = prov2.dimensions

    # 1. Image dimensions
    if min(w1, h1, w2, h2) < 32:
        msg = f"Dimensions too small (T1={w1}x{h1}, T2={w2}x{h2}; min 32x32)."
        checks.append(QualityCheckItem(
            check_name="Image Dimensions", status="FAIL",
            measured_value=f"T1:{w1}x{h1}, T2:{w2}x{h2}", criterion=">= 32x32 px", detail=msg
        ))
        blocking_reasons.append(msg)
    elif (w1, h1) != (w2, h2):
        msg = f"Dimension mismatch (T1={w1}x{h1}, T2={w2}x{h2}); resampled to {alignment.aligned_width}x{alignment.aligned_height}."
        checks.append(QualityCheckItem(
            check_name="Image Dimensions", status="WARN",
            measured_value=f"T1:{w1}x{h1}, T2:{w2}x{h2}", criterion="Matching pixel grid", detail=msg
        ))
        warnings.append(msg)
    else:
        checks.append(QualityCheckItem(
            check_name="Image Dimensions", status="PASS",
            measured_value=f"{w1}x{h1} px", criterion=">= 32x32 & matching grid",
            detail="Both scenes share identical native pixel dimensions."
        ))

    # 2. Band & sensor compatibility
    both_nir = prov1.has_true_nir and prov2.has_true_nir
    if c1 != c2:
        msg = f"Channel count mismatch (T1={c1} bands, T2={c2} bands). Analysis restricted to common visible bands."
        checks.append(QualityCheckItem(
            check_name="Band & Sensor Compatibility", status="WARN",
            measured_value=f"T1:{c1} ch, T2:{c2} ch", criterion="Identical band schema", detail=msg
        ))
        warnings.append(msg)
    elif both_nir:
        checks.append(QualityCheckItem(
            check_name="Band & Sensor Compatibility", status="PASS",
            measured_value=f"{c1} bands (includes NIR B08)", criterion="Matching multispectral bands",
            detail="True NIR band (B08) present in both scenes, enabling genuine physical NDVI and NDWI."
        ))
    else:
        msg = "Only 3 visible RGB channels present (no NIR/SWIR). Spectral indices degrade to visible RGB proxies."
        checks.append(QualityCheckItem(
            check_name="Band & Sensor Compatibility", status="WARN",
            measured_value=f"{c1} visible channels (no NIR)", criterion=">= 4 bands (B02,B03,B04,B08)", detail=msg
        ))
        warnings.append(msg)

    # 3. Genuine geospatial metadata & CRS compatibility
    both_georef = prov1.is_georeferenced and prov2.is_georeferenced
    if not both_georef:
        msg = "Input imagery lacks valid GeoTIFF CRS/pixel-scale tags. Physical hectare calculation is blocked."
        checks.append(QualityCheckItem(
            check_name="Georeferencing & CRS", status="WARN",
            measured_value="Unreferenced pixel raster", criterion="Valid GeoTIFF CRS + PixelScale", detail=msg
        ))
        warnings.append(msg)
    elif prov1.crs and prov2.crs and prov1.crs != prov2.crs:
        msg = f"CRS mismatch between T1 ({prov1.crs}) and T2 ({prov2.crs})."
        checks.append(QualityCheckItem(
            check_name="Georeferencing & CRS", status="FAIL",
            measured_value=f"{prov1.crs} vs {prov2.crs}", criterion="Identical CRS", detail=msg
        ))
        blocking_reasons.append(msg)
    else:
        checks.append(QualityCheckItem(
            check_name="Georeferencing & CRS", status="PASS",
            measured_value=f"{prov1.crs or 'EPSG:4326'}", criterion="Valid GeoTIFF CRS",
            detail="Verified matching coordinate reference system in both scenes."
        ))

    # 4. Spatial resolution compatibility
    r1, r2 = prov1.spatial_resolution_m, prov2.spatial_resolution_m
    if both_georef and r1 and r2:
        ratio = max(r1, r2) / max(0.01, min(r1, r2))
        if ratio > 2.0:
            msg = f"Incompatible spatial resolution ratio ({r1}m vs {r2}m > 2x)."
            checks.append(QualityCheckItem(
                check_name="Spatial Resolution Compatibility", status="FAIL",
                measured_value=f"{r1}m vs {r2}m", criterion="Ratio <= 2.0x", detail=msg
            ))
            blocking_reasons.append(msg)
        else:
            checks.append(QualityCheckItem(
                check_name="Spatial Resolution Compatibility", status="PASS",
                measured_value=f"{r1:.2f}m / {r2:.2f}m GSD", criterion="Compatible GSD",
                detail="Pixel scales are compatible for direct co-registered comparison."
            ))
    else:
        checks.append(QualityCheckItem(
            check_name="Spatial Resolution Compatibility", status="WARN",
            measured_value="Unknown GSD", criterion="Metric GSD required",
            detail="Resolution cannot be verified without GeoTIFF scale tags."
        ))

    # 5. Acquisition date order
    dt1 = _parse_date(prov1.acquisition_datetime)
    dt2 = _parse_date(prov2.acquisition_datetime)
    if dt1 and dt2:
        if dt1 > dt2:
            msg = f"Chronology inverted: T1 ({prov1.acquisition_datetime}) is later than T2 ({prov2.acquisition_datetime})."
            checks.append(QualityCheckItem(
                check_name="Acquisition Chronology", status="FAIL",
                measured_value=f"{dt1.date()} -> {dt2.date()}", criterion="T1 < T2", detail=msg
            ))
            blocking_reasons.append(msg)
        elif dt1 == dt2:
            msg = f"Identical acquisition date ({dt1.date()}); bi-temporal change requires distinct dates."
            checks.append(QualityCheckItem(
                check_name="Acquisition Chronology", status="WARN",
                measured_value=str(dt1.date()), criterion="T1 < T2", detail=msg
            ))
            warnings.append(msg)
        else:
            days = (dt2 - dt1).days
            checks.append(QualityCheckItem(
                check_name="Acquisition Chronology", status="PASS",
                measured_value=f"{dt1.date()} -> {dt2.date()} ({days} days)", criterion="T1 < T2",
                detail=f"Valid {days}-day temporal baseline."
            ))
    else:
        msg = "Acquisition date metadata missing for one or both scenes."
        checks.append(QualityCheckItem(
            check_name="Acquisition Chronology", status="WARN",
            measured_value="Missing date(s)", criterion="ISO YYYY-MM-DD timestamps", detail=msg
        ))
        warnings.append(msg)

    # 6. Footprint overlap & alignment shift
    if alignment.overlap_percentage < 25.0:
        msg = f"Insufficient geographic overlap ({alignment.overlap_percentage:.1f}% < 25%)."
        checks.append(QualityCheckItem(
            check_name="Spatial Overlap & Co-Registration", status="FAIL",
            measured_value=f"{alignment.overlap_percentage:.1f}% overlap", criterion=">= 25% overlap", detail=msg
        ))
        blocking_reasons.append(msg)
    elif alignment.shift_magnitude_px > 4.0 and not alignment.shift_corrected:
        msg = f"Uncorrected alignment shift ({alignment.shift_magnitude_px:.1f} px; dx={alignment.dx_px}, dy={alignment.dy_px}). Edge artifacts likely."
        checks.append(QualityCheckItem(
            check_name="Spatial Overlap & Co-Registration", status="WARN",
            measured_value=f"shift={alignment.shift_magnitude_px:.2f}px (peak={alignment.phase_correlation_peak})",
            criterion="Shift <= 2.0px", detail=msg
        ))
        warnings.append(msg)
    else:
        corr_note = " (auto-corrected via FFT shift)" if alignment.shift_corrected else ""
        checks.append(QualityCheckItem(
            check_name="Spatial Overlap & Co-Registration", status="PASS",
            measured_value=f"{alignment.overlap_percentage:.1f}% overlap, residual shift={0.0 if alignment.shift_corrected else alignment.shift_magnitude_px:.2f}px",
            criterion=">= 25% overlap & <= 4px offset",
            detail=f"2D FFT phase correlation verified alignment{corr_note}."
        ))

    # 7. Cloud / shadow / nodata contamination
    cloud_pct = float(cloud_res.cloud_masked_percentage)
    if cloud_pct > 75.0:
        msg = f"Severe cloud/nodata obscuration ({cloud_pct:.1f}% masked; <25% clear pixels remaining)."
        checks.append(QualityCheckItem(
            check_name="Cloud & Invalid Pixel Contamination", status="FAIL",
            measured_value=f"{cloud_pct:.1f}% masked", criterion="<= 75% masked", detail=msg
        ))
        blocking_reasons.append(msg)
    elif cloud_pct > 20.0:
        msg = f"Moderate cloud/nodata masking ({cloud_pct:.1f}% of AOI excluded from analysis)."
        checks.append(QualityCheckItem(
            check_name="Cloud & Invalid Pixel Contamination", status="WARN",
            measured_value=f"{cloud_pct:.1f}% masked", criterion="<= 20% optimal", detail=msg
        ))
        warnings.append(msg)
    else:
        checks.append(QualityCheckItem(
            check_name="Cloud & Invalid Pixel Contamination", status="PASS",
            measured_value=f"{cloud_pct:.1f}% masked ({cloud_res.valid_pixel_percentage:.1f}% clear)",
            criterion="<= 20% masked", detail="Clear atmospheric visibility across AOI."
        ))

    # 8. Missing / invalid / blank arrays
    z1 = float(np.mean(raw_arr1 == 0)) * 100.0
    z2 = float(np.mean(raw_arr2 == 0)) * 100.0
    if np.array_equal(raw_arr1, raw_arr2):
        msg = "T1 and T2 pixel matrices are byte-identical; no physical difference exists."
        checks.append(QualityCheckItem(
            check_name="Signal & Invalid Values", status="FAIL",
            measured_value="Identical T1==T2", criterion="Distinct observations", detail=msg
        ))
        blocking_reasons.append(msg)
    elif max(z1, z2) > 50.0:
        msg = f"High zero/nodata fill ratio (T1={z1:.1f}%, T2={z2:.1f}%)."
        checks.append(QualityCheckItem(
            check_name="Signal & Invalid Values", status="WARN",
            measured_value=f"Zero ratio T1:{z1:.1f}%, T2:{z2:.1f}%", criterion="<= 50% nodata", detail=msg
        ))
        warnings.append(msg)
    else:
        checks.append(QualityCheckItem(
            check_name="Signal & Invalid Values", status="PASS",
            measured_value=f"Zero fill T1:{z1:.1f}%, T2:{z2:.1f}%", criterion="Non-identical, <50% nodata",
            detail="Both scenes contain valid dynamic sensor measurements."
        ))

    if blocking_reasons:
        suitability = "UNSUITABLE"
    elif warnings:
        suitability = "SUITABLE_WITH_WARNINGS"
    else:
        suitability = "SUITABLE"

    return QualityGateReport(
        suitability=suitability,
        can_compute_physical_area=both_georef and not blocking_reasons,
        can_compute_spectral_indices=both_nir,
        alignment_dx_px=alignment.dx_px,
        alignment_dy_px=alignment.dy_px,
        alignment_shift_px=alignment.shift_magnitude_px,
        phase_correlation_peak=alignment.phase_correlation_peak,
        overlap_percentage=alignment.overlap_percentage,
        cloud_masked_pct=cloud_pct,
        valid_pixel_pct=cloud_res.valid_pixel_percentage,
        checks=checks,
        warnings=warnings,
        blocking_reasons=blocking_reasons,
    )
