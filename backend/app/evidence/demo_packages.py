"""
SatQuery AI v2 - Verified Real Copernicus Offline Demo Packages
Provides genuine archived ESA Sentinel-2 L2A (4-band B02/B03/B04/B08)
and Sentinel-1A RTC SAR (VV/VH) GeoTIFF investigations for zero-network evaluation.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np

try:
    import tifffile
    HAS_TIFFFILE = True
except ImportError:
    tifffile = None
    HAS_TIFFFILE = False

from backend.app.config import settings


VERIFIED_DEMO_CASES: Dict[str, Dict[str, Any]] = {
    "vijayawada_flood_2024_verified": {
        "id": "vijayawada_flood_2024_verified",
        "title": "Vijayawada / Krishna River Flood Verification (2024 S2 + Sentinel-1 SAR)",
        "category": "Flood Verification with Cross-Sensor SAR Corroboration",
        "aoi": "Vijayawada & Prakasam Barrage Corridor, Andhra Pradesh, India",
        "bbox": [80.58, 16.45, 80.71, 16.57],
        "default_query": "Verify surface water expansion and flood extent across the Krishna River / Vijayawada basin using Sentinel-2 optical and Sentinel-1 SAR corroboration.",
        "t1_optical": {
            "path": "data/copernicus_cache/process_rasters/S2B_20240618_VJA_2024-06-18_f5639e27cc5f.tif",
            "provider": "ESA Copernicus / AWS Element 84 Earth Search COG",
            "mission": "Sentinel-2B",
            "sensor": "MSI (MultiSpectral Instrument)",
            "product_id": "S2B_44QMD_20240618_0_L2A",
            "scene_id": "S2B_MSIL2A_20240618T045659_T44QMD",
            "acquisition_datetime": "2024-06-18",
            "processing_level": "Level-2A (BOA Surface Reflectance)",
            "cloud_cover_pct": 18.7,
            "bands": ["B02 (Blue)", "B03 (Green)", "B04 (Red)", "B08 (NIR)"],
            "retrieval_source": "Element 84 Earth Search Open Sentinel-2 L2A COG (Tile 44QMD)",
        },
        "t2_optical": {
            "path": "data/copernicus_cache/process_rasters/S2A_20241001_VJA_2024-10-01_49c09472f56b.tif",
            "provider": "ESA Copernicus / AWS Element 84 Earth Search COG",
            "mission": "Sentinel-2A",
            "sensor": "MSI (MultiSpectral Instrument)",
            "product_id": "S2A_44QMD_20241001_0_L2A",
            "scene_id": "S2A_MSIL2A_20241001T045701_T44QMD",
            "acquisition_datetime": "2024-10-01",
            "processing_level": "Level-2A (BOA Surface Reflectance)",
            "cloud_cover_pct": 15.6,
            "bands": ["B02 (Blue)", "B03 (Green)", "B04 (Red)", "B08 (NIR)"],
            "retrieval_source": "Element 84 Earth Search Open Sentinel-2 L2A COG (Tile 44QMD)",
        },
        "sar_pre": {
            "path": "data/copernicus_cache/process_rasters/S1A_20240820_VJA_2024-08-20_a1b5596f873f.tif",
            "provider": "ESA Copernicus / Microsoft Planetary Computer S1-RTC",
            "mission": "Sentinel-1A",
            "sensor": "C-SAR (IW GRD Radiometrically Terrain Corrected)",
            "product_id": "S1A_IW_GRDH_1SDV_20240820T003107_055289_06BD9B",
            "scene_id": "S1A_IW_GRDH_20240820_PRE_FLOOD",
            "acquisition_datetime": "2024-08-20",
            "processing_level": "RTC Gamma0 (Linear Backscatter)",
            "bands": ["VV", "VH"],
            "retrieval_source": "Microsoft Planetary Computer Open Sentinel-1 RTC COG",
        },
        "sar_post": {
            "path": "data/copernicus_cache/process_rasters/S1A_20240901_VJA_2024-09-01_ef2381cbd805.tif",
            "provider": "ESA Copernicus / Microsoft Planetary Computer S1-RTC",
            "mission": "Sentinel-1A",
            "sensor": "C-SAR (IW GRD Radiometrically Terrain Corrected)",
            "product_id": "S1A_IW_GRDH_1SDV_20240901T003107_055464_06C415",
            "scene_id": "S1A_IW_GRDH_20240901_PEAK_FLOOD",
            "acquisition_datetime": "2024-09-01",
            "processing_level": "RTC Gamma0 (Linear Backscatter)",
            "bands": ["VV", "VH"],
            "retrieval_source": "Microsoft Planetary Computer Open Sentinel-1 RTC COG",
        },
    },
    "vijayawada_multiyear_2020_2024_verified": {
        "id": "vijayawada_multiyear_2020_2024_verified",
        "title": "Vijayawada Multi-Year Surface Change (Dec 2020 vs Dec 2024 Sentinel-2 L2A)",
        "category": "Multi-Year Optical Change Verification (Same-Season Dec Baseline)",
        "aoi": "Vijayawada & Krishna Basin, Andhra Pradesh, India",
        "bbox": [80.58, 16.45, 80.71, 16.57],
        "default_query": "Verify multi-year land cover and river surface changes between December 2020 and December 2024 using true 4-band Sentinel-2 reflectance.",
        "t1_optical": {
            "path": "data/copernicus_cache/process_rasters/S2B_MSIL2A_20201206T050159_N0500_R119_T44QMD_20230302T093318_2020-12-06_0674ca4ad7c3.tif",
            "provider": "ESA Copernicus / Sentinel-2 L2A Archive",
            "mission": "Sentinel-2B",
            "sensor": "MSI (MultiSpectral Instrument)",
            "product_id": "S2B_MSIL2A_20201206T050159_N0500_R119_T44QMD",
            "scene_id": "S2B_MSIL2A_20201206_T44QMD",
            "acquisition_datetime": "2020-12-06",
            "processing_level": "Level-2A (BOA Surface Reflectance)",
            "cloud_cover_pct": None,
            "bands": ["B02 (Blue)", "B03 (Green)", "B04 (Red)", "B08 (NIR)"],
            "retrieval_source": "Cached Sentinel-2 L2A 4-band GeoTIFF (Tile 44QMD)",
        },
        "t2_optical": {
            "path": "data/copernicus_cache/process_rasters/S2A_MSIL2A_20241230T050221_N0511_R119_T44QMD_20241230T080646_2024-12-30_44dcb2534152.tif",
            "provider": "ESA Copernicus / Sentinel-2 L2A Archive",
            "mission": "Sentinel-2A",
            "sensor": "MSI (MultiSpectral Instrument)",
            "product_id": "S2A_MSIL2A_20241230T050221_N0511_R119_T44QMD",
            "scene_id": "S2A_MSIL2A_20241230_T44QMD",
            "acquisition_datetime": "2024-12-30",
            "processing_level": "Level-2A (BOA Surface Reflectance)",
            "cloud_cover_pct": None,
            "bands": ["B02 (Blue)", "B03 (Green)", "B04 (Red)", "B08 (NIR)"],
            "retrieval_source": "Cached Sentinel-2 L2A 4-band GeoTIFF (Tile 44QMD)",
        },
    },
}


def list_verified_demo_cases() -> List[Dict[str, Any]]:
    """Lists verified real-satellite demo cases whose GeoTIFF files exist on disk."""
    available: List[Dict[str, Any]] = []
    for key, spec in VERIFIED_DEMO_CASES.items():
        p1 = settings.ROOT_DIR / spec["t1_optical"]["path"]
        p2 = settings.ROOT_DIR / spec["t2_optical"]["path"]
        if p1.exists() and p2.exists():
            has_sar = bool(
                spec.get("sar_pre")
                and spec.get("sar_post")
                and (settings.ROOT_DIR / spec["sar_pre"]["path"]).exists()
                and (settings.ROOT_DIR / spec["sar_post"]["path"]).exists()
            )
            available.append({
                "id": spec["id"],
                "title": spec["title"],
                "category": spec["category"],
                "aoi": spec["aoi"],
                "bbox": spec["bbox"],
                "default_query": spec["default_query"],
                "t1_date": spec["t1_optical"]["acquisition_datetime"],
                "t2_date": spec["t2_optical"]["acquisition_datetime"],
                "has_sar_corroboration": has_sar,
                "sar_dates": (
                    f"{spec['sar_pre']['acquisition_datetime']} vs {spec['sar_post']['acquisition_datetime']}"
                    if has_sar else None
                ),
            })
    return available


def load_verified_demo_case(case_id: str) -> Optional[Dict[str, Any]]:
    """Loads raw GeoTIFF arrays, binary bytes, and declared metadata for a verified demo case."""
    spec = VERIFIED_DEMO_CASES.get(case_id)
    if not spec or not HAS_TIFFFILE:
        return None

    def _read_tif(entry: Dict[str, Any]):
        fpath = settings.ROOT_DIR / entry["path"]
        if not fpath.exists():
            return None, None, None
        raw_bytes = fpath.read_bytes()
        arr = tifffile.imread(str(fpath))
        if arr.ndim == 3 and arr.shape[0] in (1, 2, 3, 4, 8) and arr.shape[0] < arr.shape[1]:
            arr = np.transpose(arr, (1, 2, 0))
        return arr, raw_bytes, fpath.name

    arr1, b1, fn1 = _read_tif(spec["t1_optical"])
    arr2, b2, fn2 = _read_tif(spec["t2_optical"])
    if arr1 is None or arr2 is None:
        return None

    sar_pre = sar_post = sar_b1 = sar_b2 = None
    if spec.get("sar_pre") and spec.get("sar_post"):
        sar_pre, sar_b1, _ = _read_tif(spec["sar_pre"])
        sar_post, sar_b2, _ = _read_tif(spec["sar_post"])

    return {
        "spec": spec,
        "arr1": arr1,
        "arr2": arr2,
        "b1": b1,
        "b2": b2,
        "fn1": fn1,
        "fn2": fn2,
        "sar_pre": sar_pre,
        "sar_post": sar_post,
        "sar_b1": sar_b1,
        "sar_b2": sar_b2,
    }
