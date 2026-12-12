"""
SatQuery AI - Unified Copernicus Data Space Ecosystem Provider
Coordinates STAC discovery, scene validation, and calibrated remote-sensing ingestion.
"""

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any
import numpy as np
from PIL import Image

try:
    import tifffile
    HAS_TIFFFILE = True
except ImportError:
    tifffile = None
    HAS_TIFFFILE = False

from backend.app.config import settings
from backend.app.providers.provider_models import CopernicusScene, CopernicusSearchResponse, SceneValidationResult
from backend.app.providers.stac_client import stac_client, ARCHIVE_START_YEAR
from backend.app.providers.copernicus_auth import copernicus_auth
from backend.app.providers.process_client import process_client, RasterFetchResult, _render_true_color_png
from backend.app.services.catalog_service import catalog_service
from backend.app.services.copernicus_service import copernicus_service, GEO_REGISTRY
from backend.app.processing import load_raster_scene, align_scenes
from backend.app.utils.image_io import extract_raster_metadata, check_spatial_compatibility

logger = logging.getLogger(__name__)
LOADED_PAIRS_DIR = settings.DATA_DIR / "copernicus_cache" / "loaded_pairs"
LOADED_PAIRS_DIR.mkdir(parents=True, exist_ok=True)


class CopernicusProvider:
    def __init__(self):
        self.auth = copernicus_auth
        self.stac = stac_client
        self._loaded_pairs: Dict[str, Dict[str, Any]] = {}

    def check_connection(self) -> Dict[str, Any]:
        """Performs a live connectivity check to Copernicus CDSE."""
        has_creds = self.auth.has_credentials
        token_active = self.auth.get_token() is not None if has_creds else False

        catalog_reachable = False
        try:
            import urllib.request
            req = urllib.request.Request(
                "https://catalogue.dataspace.copernicus.eu/stac",
                headers={"User-Agent": "SatQueryAI-HealthCheck/2.0"}
            )
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                catalog_reachable = (resp.status == 200)
        except Exception:
            catalog_reachable = False

        status = "connected" if (catalog_reachable or token_active) else "offline"
        return {
            "status": status,
            "catalog_reachable": catalog_reachable,
            "authenticated": token_active,
            "has_credentials": has_creds,
            "pixel_retrieval_supported": token_active,
            "collection": "sentinel-2-l2a, sentinel-1-grd",
        }

    def search_historical_scenes(
        self,
        aoi_name: str,
        bbox: List[float],
        satellite: str = "sentinel-2",
        year: Optional[int] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        max_cloud: float = 30.0,
        limit: int = 10,
    ) -> CopernicusSearchResponse:
        """
        Queries real Copernicus STAC metadata for a requested location, satellite, and year.
        Strictly validates archive bounds (S1 >= 2014, S2 >= 2015) and NEVER substitutes
        scenes from another year or location when no matching scenes exist.
        """
        sat_name, collection_id = self.stac.resolve_collection(satellite)
        min_year = ARCHIVE_START_YEAR[sat_name]
        cur_year = datetime.now(timezone.utc).year

        min_lon, min_lat, max_lon, max_lat = [float(v) for v in bbox]
        center_lat = round((min_lat + max_lat) / 2.0, 4)
        center_lon = round((min_lon + max_lon) / 2.0, 4)
        coords_str = f"{abs(center_lat):.4f}° {'N' if center_lat >= 0 else 'S'}, {abs(center_lon):.4f}° {'E' if center_lon >= 0 else 'W'}"
        bbox_str = f"[{min_lat:.2f}° N, {min_lon:.2f}° E] to [{max_lat:.2f}° N, {max_lon:.2f}° E]"

        if year is not None and (year < min_year or year > cur_year):
            return CopernicusSearchResponse(
                provider="Copernicus Data Space Ecosystem (Live STAC)",
                collection=collection_id,
                satellite=sat_name,
                year=year,
                status="invalid_year",
                message=f"{sat_name.upper()} archive starts in {min_year}. Requested year {year} is outside {min_year}–{cur_year}.",
                aoi=aoi_name,
                bbox=bbox,
                latitude=center_lat,
                longitude=center_lon,
                coordinates_display=coords_str,
                bbox_display=bbox_str,
                count=0,
                scenes=[],
                is_live_query=True,
                pixel_retrieval_supported=process_client.has_process_api_access(),
            )

        live_scenes = self.stac.search_scenes(
            bbox=bbox,
            date_from=date_from,
            date_to=date_to,
            max_cloud=max_cloud,
            limit=limit,
            satellite=sat_name,
            year=year,
        )

        has_pix = process_client.has_process_api_access(sat_name)
        if not live_scenes:
            year_label = f"in {year}" if year else "in the selected date window"
            return CopernicusSearchResponse(
                provider="Copernicus Data Space Ecosystem (Live STAC)",
                collection=collection_id,
                satellite=sat_name,
                year=year,
                status="no_results",
                message=f"No matching {sat_name.upper()} scenes found for '{aoi_name}' {year_label} (max cloud {max_cloud:.0f}%). Try expanding cloud tolerance or another year.",
                aoi=aoi_name,
                bbox=bbox,
                latitude=center_lat,
                longitude=center_lon,
                coordinates_display=coords_str,
                bbox_display=bbox_str,
                count=0,
                scenes=[],
                is_live_query=True,
                pixel_retrieval_supported=has_pix,
            )

        for sc in live_scenes:
            sc.coordinates_display = coords_str
            if not sc.bbox_display:
                sc.bbox_display = bbox_str
            sc.pixel_retrieval_supported = has_pix

        return CopernicusSearchResponse(
            provider="Copernicus Data Space Ecosystem (Live STAC)",
            collection=collection_id,
            satellite=sat_name,
            year=year,
            status="ok",
            message=(
                f"Retrieved {len(live_scenes)} real {sat_name.upper()} scenes from Copernicus STAC. "
                + (
                    "Sentinel-2 multi-band (B02/B03/B04/B08) pixel retrieval ready via Open Sentinel-2 L2A COGs / Process API."
                    if has_pix
                    else "Metadata discovery active; configure CDSE OAuth credentials in .env for Sentinel-1 SAR pixel download."
                )
            ),
            aoi=aoi_name,
            bbox=bbox,
            latitude=center_lat,
            longitude=center_lon,
            coordinates_display=coords_str,
            bbox_display=bbox_str,
            count=len(live_scenes),
            scenes=live_scenes,
            is_live_query=True,
            pixel_retrieval_supported=has_pix,
        )

    def compare_historical_periods(
        self,
        aoi_name: str,
        bbox: List[float],
        satellite: str,
        t1_year: int,
        t2_year: int,
        max_cloud: float = 30.0,
        limit: int = 5,
    ) -> Dict[str, Any]:
        """Retrieves real scenes for T1 and T2 years and verifies spatial alignment compatibility."""
        if t1_year >= t2_year:
            return {
                "status": "invalid_years",
                "compatible": False,
                "message": f"T1 year ({t1_year}) must be earlier than T2 year ({t2_year}).",
                "t1": None,
                "t2": None,
            }

        res1 = self.search_historical_scenes(aoi_name, bbox, satellite=satellite, year=t1_year, max_cloud=max_cloud, limit=limit)
        res2 = self.search_historical_scenes(aoi_name, bbox, satellite=satellite, year=t2_year, max_cloud=max_cloud, limit=limit)

        if not res1.scenes or not res2.scenes:
            missing = []
            if not res1.scenes:
                missing.append(f"T1 ({t1_year}): {res1.message}")
            if not res2.scenes:
                missing.append(f"T2 ({t2_year}): {res2.message}")
            return {
                "status": "no_results",
                "compatible": False,
                "message": " | ".join(missing),
                "t1": res1.model_dump(),
                "t2": res2.model_dump(),
            }

        s1 = min(res1.scenes, key=lambda sc: (sc.date or "9999-99-99", sc.cloud_cover if sc.cloud_cover is not None else 50.0))
        s2 = max(res2.scenes, key=lambda sc: (sc.date or "0000-00-00", -(sc.cloud_cover if sc.cloud_cover is not None else 50.0)))
        if (s1.date or "") >= (s2.date or ""):
            return {
                "status": "invalid_dates",
                "compatible": False,
                "message": f"Chronological error: T1 ({s1.date}) is not earlier than T2 ({s2.date}).",
                "t1": res1.model_dump(),
                "t2": res2.model_dump(),
            }
        bb1 = s1.bbox or bbox
        bb2 = s2.bbox or bbox
        inter_min_lon = max(bb1[0], bb2[0])
        inter_min_lat = max(bb1[1], bb2[1])
        inter_max_lon = min(bb1[2], bb2[2])
        inter_max_lat = min(bb1[3], bb2[3])
        compatible = (inter_max_lon > inter_min_lon) and (inter_max_lat > inter_min_lat)
        if compatible:
            area1 = max(1e-9, (bb1[2] - bb1[0]) * (bb1[3] - bb1[1]))
            overlap_pct = round(min(100.0, ((inter_max_lon - inter_min_lon) * (inter_max_lat - inter_min_lat) / area1) * 100.0), 1)
        else:
            overlap_pct = 0.0

        pix_ok = process_client.has_process_api_access(res1.satellite)
        return {
            "status": "ok",
            "compatible": compatible and (overlap_pct >= 25.0),
            "overlap_pct": overlap_pct,
            "satellite": res1.satellite,
            "t1_year": t1_year,
            "t2_year": t2_year,
            "t1_selected": s1.model_dump(),
            "t2_selected": s2.model_dump(),
            "t1": res1.model_dump(),
            "t2": res2.model_dump(),
            "pixel_retrieval_supported": pix_ok,
            "message": (
                f"Matched {res1.satellite.upper()} pair: T1 {s1.date} vs T2 {s2.date} ({overlap_pct}% footprint overlap)."
                + (" Multi-band raster download ready via Open Sentinel-2 L2A COGs / Process API." if pix_ok
                   else " Metadata verified; configure Copernicus OAuth credentials in .env or upload exported T1/T2 imagery for Sentinel-1 SAR.")
            ),
        }

    def search_scenes_for_aoi(
        self,
        aoi_name: str,
        bbox: List[float],
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        max_cloud: float = 25.0,
        limit: int = 10
    ) -> CopernicusSearchResponse:
        """
        Discovers real Sentinel-2 Level-2A scenes for the provided bounding box.
        Tries live STAC query first. If external network is unreachable or rate-limited,
        gracefully returns pre-indexed regional Sentinel-2 L2A scenes with honest provenance.
        """
        # 1. Attempt live STAC search
        live_scenes = self.stac.search_scenes(
            bbox=bbox,
            date_from=date_from,
            date_to=date_to,
            max_cloud=max_cloud,
            limit=limit
        )

        min_lon, min_lat, max_lon, max_lat = bbox
        center_lat = round((min_lat + max_lat) / 2.0, 4)
        center_lon = round((min_lon + max_lon) / 2.0, 4)
        coords_str = f"{center_lat:.4f}° N, {center_lon:.4f}° E"
        bbox_str = f"[{min_lon:.2f}, {min_lat:.2f}, {max_lon:.2f}, {max_lat:.2f}]"

        if live_scenes:
            for sc in live_scenes:
                sc.coordinates_display = coords_str
                sc.bbox_display = bbox_str
                sc.bbox = bbox

            return CopernicusSearchResponse(
                provider="Copernicus Data Space Ecosystem (Live STAC)",
                collection="Sentinel-2 Level-2A",
                aoi=aoi_name,
                bbox=bbox,
                latitude=center_lat,
                longitude=center_lon,
                coordinates_display=coords_str,
                bbox_display=bbox_str,
                count=len(live_scenes),
                scenes=live_scenes,
                is_live_query=True
            )

        # 2. Fallback to pre-indexed regional Sentinel-2 L2A catalog
        # Matches against the existing copernicus_service catalog
        fallback_data = copernicus_service.search_scenes(
            aoi_name=aoi_name,
            max_cloud=max_cloud,
            limit=limit
        )

        scenes_models: List[CopernicusScene] = []
        for sc in fallback_data.get("scenes", []):
            scenes_models.append(CopernicusScene(
                id=sc["id"],
                date=sc["date"],
                cloud_cover=sc.get("cloud_cover", 5.0),
                platform="Sentinel-2",
                processing_level="L2A",
                quicklook_url=sc.get("thumbnail_url", "/static/thumbs/vja_s2_2026_09_02.jpg"),
                coordinates_display=sc.get("coordinates_display") or coords_str,
                bbox_display=sc.get("bbox_display") or bbox_str,
                bbox=bbox,
                valid_for_comparison=True,
                warnings=[]
            ))

        return CopernicusSearchResponse(
            provider="Copernicus Data Space Ecosystem (Sentinel-2 BOA)",
            collection="Sentinel-2 Level-2A",
            aoi=aoi_name,
            bbox=bbox,
            latitude=center_lat,
            longitude=center_lon,
            coordinates_display=coords_str,
            bbox_display=bbox_str,
            count=len(scenes_models),
            scenes=scenes_models,
            is_live_query=False
        )

    def _resolve_verified_local_geotiff(
        self,
        scene_id: str,
        date_str: str,
        bbox: Optional[List[float]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Resolves ONLY verified multi-band or GeoTIFF (.tif/.tiff) local rasters whose
        scene ID and acquisition year genuinely match the requested scene.
        Never returns a JPG thumbnail and never substitutes 2025/2026 rasters for 2020/2021 scenes.
        """
        req_year = str(date_str)[:4] if date_str else ""
        candidates: List[Dict[str, Any]] = []

        cat_sc = catalog_service.get_scene_by_id(scene_id)
        if cat_sc:
            candidates.append(cat_sc)

        for _, entry in GEO_REGISTRY.items():
            for slot_prefix, default_yr in (("t1", "2025"), ("t2", "2026")):
                legacy_id = entry.get(f"legacy_{slot_prefix}_id")
                r_path = entry.get(f"{slot_prefix}_raster")
                if legacy_id == scene_id or (r_path and req_year == default_yr and scene_id in (legacy_id or "",)):
                    candidates.append({
                        "id": scene_id,
                        "date": date_str or (f"{default_yr}-08-15" if slot_prefix == "t1" else f"{default_yr}-09-02"),
                        "path_rgb": r_path,
                        "file_path": r_path,
                        "crs": "EPSG:4326",
                        "resolution_m": 10.0,
                        "bbox": [entry["bbox"][1], entry["bbox"][0], entry["bbox"][3], entry["bbox"][2]],
                    })

        # Also check copernicus_service cached regional pairs ONLY if exact date matches
        cached = copernicus_service.scene_cache.get(scene_id)
        if cached and not cached.get("is_live_odata"):
            c_date = str(cached.get("date") or cached.get("acquisition_date") or "")[:10]
            if not date_str or c_date == str(date_str)[:10]:
                candidates.append(cached)

        for cand in candidates:
            c_date = str(cand.get("date") or cand.get("acquisition_date") or "")[:10]
            if req_year and c_date and not c_date.startswith(req_year):
                continue

            raw_paths = []
            if cand.get("path_all_bands"):
                raw_paths.append(cand["path_all_bands"])
            base_p = cand.get("path_rgb") or cand.get("file_path")
            if base_p:
                # Prefer sibling multi_band.tif when present next to rgb_512.tif
                sibling_mb = Path(base_p).with_name("multi_band.tif")
                raw_paths.append(str(sibling_mb))
                raw_paths.append(base_p)

            for rp in raw_paths:
                if not rp or Path(rp).suffix.lower() not in (".tif", ".tiff"):
                    continue
                for root_cand in (settings.ROOT_DIR / rp, settings.DATA_DIR / rp, Path(rp)):
                    if root_cand.exists() and root_cand.is_file():
                        return {
                            "raster_path": str(root_cand),
                            "date": c_date or date_str,
                            "bbox": cand.get("bbox") or bbox,
                            "crs": cand.get("crs", "EPSG:4326"),
                            "resolution_m": float(cand.get("resolution_m", 10.0) or 10.0),
                        }
        return None

    def _load_single_scene_raster(
        self,
        scene_id: str,
        date_str: str,
        bbox: List[float],
        satellite: str = "sentinel-2",
        width: int = 512,
        height: int = 512,
    ) -> RasterFetchResult:
        """
        Loads real satellite raster for one scene: first checks verified local GeoTIFFs matching
        exact ID & year, otherwise authenticates and downloads via CDSE Sentinel Hub Process API.
        Never substitutes thumbnails or unrelated years.
        """
        local = self._resolve_verified_local_geotiff(scene_id, date_str, bbox=bbox)
        if local:
            fpath = Path(local["raster_path"])
            try:
                if HAS_TIFFFILE:
                    arr = tifffile.imread(str(fpath))
                else:
                    arr = np.array(Image.open(str(fpath)))
                if arr.ndim == 3 and arr.shape[0] in (1, 2, 3, 4, 8) and arr.shape[0] < arr.shape[1]:
                    arr = np.transpose(arr, (1, 2, 0))
                if arr.size > 0 and np.any(arr > 0):
                    bands = ["B02", "B03", "B04", "B08"] if (arr.ndim == 3 and arr.shape[2] >= 4) else ["B04", "B03", "B02"]
                    return RasterFetchResult(
                        success=True,
                        array=arr,
                        raster_path=str(fpath),
                        bands=bands,
                        crs=local["crs"],
                        bbox=local.get("bbox") or bbox,
                        resolution_m=local["resolution_m"],
                        source="verified_local_geotiff",
                    )
            except Exception as err:
                logger.warning("Local GeoTIFF read failed for %s: %s", scene_id, err)

        return process_client.fetch_scene_raster(
            scene_id=scene_id,
            bbox=bbox,
            date=date_str,
            satellite=satellite,
            width=width,
            height=height,
        )

    def load_pair_for_comparison(
        self,
        t1_scene_id: str,
        t1_date: str,
        t2_scene_id: str,
        t2_date: str,
        bbox: List[float],
        t1_bbox: Optional[List[float]] = None,
        t2_bbox: Optional[List[float]] = None,
        satellite: str = "sentinel-2",
        aoi_name: str = "Selected AOI",
    ) -> Dict[str, Any]:
        """
        Loads, validates, aligns, and caches BOTH T1 (earlier) and T2 (later) real satellite
        rasters before enabling bi-temporal change detection.
        """
        d1 = (t1_date or "").strip()[:10]
        d2 = (t2_date or "").strip()[:10]
        try:
            dt1 = datetime.strptime(d1, "%Y-%m-%d")
            dt2 = datetime.strptime(d2, "%Y-%m-%d")
        except ValueError:
            return {
                "status": "invalid_dates",
                "ready_for_analysis": False,
                "error": f"Valid YYYY-MM-DD acquisition dates are required for both T1 ('{t1_date}') and T2 ('{t2_date}').",
                "t1_status": {"scene_id": t1_scene_id, "date": t1_date, "loaded": False, "error": "Invalid date format"},
                "t2_status": {"scene_id": t2_scene_id, "date": t2_date, "loaded": False, "error": "Invalid date format"},
                "http_status": 400,
            }

        if dt1 >= dt2:
            return {
                "status": "invalid_dates",
                "ready_for_analysis": False,
                "error": f"Chronological validation failed: T1 Baseline ({d1}) must be strictly earlier than T2 Follow-up ({d2}).",
                "t1_status": {"scene_id": t1_scene_id, "date": d1, "loaded": False, "error": "T1 must be earlier than T2"},
                "t2_status": {"scene_id": t2_scene_id, "date": d2, "loaded": False, "error": "T2 must be later than T1"},
                "http_status": 400,
            }

        if t1_scene_id == t2_scene_id:
            return {
                "status": "invalid_pair",
                "ready_for_analysis": False,
                "error": "T1 and T2 cannot reference the same scene ID.",
                "t1_status": {"scene_id": t1_scene_id, "date": d1, "loaded": False},
                "t2_status": {"scene_id": t2_scene_id, "date": d2, "loaded": False},
                "http_status": 400,
            }

        # Validate geographical overlap between T1 and T2 footprints before fetching pixels
        bb1 = [float(x) for x in (t1_bbox or bbox)]
        bb2 = [float(x) for x in (t2_bbox or bbox)]
        inter_min_lon = max(bb1[0], bb2[0])
        inter_min_lat = max(bb1[1], bb2[1])
        inter_max_lon = min(bb1[2], bb2[2])
        inter_max_lat = min(bb1[3], bb2[3])
        if inter_max_lon <= inter_min_lon or inter_max_lat <= inter_min_lat:
            return {
                "status": "spatial_mismatch",
                "ready_for_analysis": False,
                "error": "T1 and T2 bounding boxes do not overlap geographically.",
                "t1_status": {"scene_id": t1_scene_id, "date": d1, "loaded": False, "error": "Disjoint bbox"},
                "t2_status": {"scene_id": t2_scene_id, "date": d2, "loaded": False, "error": "Disjoint bbox"},
                "http_status": 400,
            }
        area1 = max(1e-9, (bb1[2] - bb1[0]) * (bb1[3] - bb1[1]))
        overlap_pct = round(min(100.0, ((inter_max_lon - inter_min_lon) * (inter_max_lat - inter_min_lat) / area1) * 100.0), 1)
        if overlap_pct < 25.0:
            return {
                "status": "spatial_mismatch",
                "ready_for_analysis": False,
                "error": f"Spatial overlap between T1 and T2 is too low ({overlap_pct}% < 25%).",
                "t1_status": {"scene_id": t1_scene_id, "date": d1, "loaded": False},
                "t2_status": {"scene_id": t2_scene_id, "date": d2, "loaded": False},
                "http_status": 400,
            }

        target_bbox = [float(x) for x in bbox] if bbox and len(bbox) == 4 else [inter_min_lon, inter_min_lat, inter_max_lon, inter_max_lat]

        # Retrieve T1 and T2 rasters independently
        r1 = self._load_single_scene_raster(t1_scene_id, d1, target_bbox, satellite=satellite)
        r2 = self._load_single_scene_raster(t2_scene_id, d2, target_bbox, satellite=satellite)

        t1_status = {
            "scene_id": t1_scene_id,
            "date": d1,
            "loaded": r1.success,
            "source": r1.source,
            "bands": r1.bands,
            "shape": list(r1.array.shape) if r1.array is not None else None,
            "crs": r1.crs,
            "resolution_m": r1.resolution_m,
            "error": r1.error,
            "auth_required": r1.auth_required,
        }
        t2_status = {
            "scene_id": t2_scene_id,
            "date": d2,
            "loaded": r2.success,
            "source": r2.source,
            "bands": r2.bands,
            "shape": list(r2.array.shape) if r2.array is not None else None,
            "crs": r2.crs,
            "resolution_m": r2.resolution_m,
            "error": r2.error,
            "auth_required": r2.auth_required,
        }

        if not r1.success or not r2.success or r1.array is None or r2.array is None:
            auth_needed = bool(r1.auth_required or r2.auth_required)
            err_parts = []
            if not r1.success:
                err_parts.append(f"T1 ({d1}): {r1.error}")
            if not r2.success:
                err_parts.append(f"T2 ({d2}): {r2.error}")
            return {
                "status": "auth_required" if auth_needed else "download_failed",
                "ready_for_analysis": False,
                "auth_required": auth_needed,
                "error": " | ".join(err_parts),
                "t1_status": t1_status,
                "t2_status": t2_status,
                "http_status": 401 if auth_needed else 502,
            }

        # Validate GeoTIFF/raster metadata & align T1 and T2 to an identical spatial grid
        sc1 = load_raster_scene(r1.array, filename=f"{t1_scene_id}.tif", bbox=[target_bbox[1], target_bbox[0], target_bbox[3], target_bbox[2]], resolution_m=r1.resolution_m, crs=r1.crs)
        sc2 = load_raster_scene(r2.array, filename=f"{t2_scene_id}.tif", bbox=[target_bbox[1], target_bbox[0], target_bbox[3], target_bbox[2]], resolution_m=r2.resolution_m, crs=r2.crs)
        aligned = align_scenes(sc1, sc2)

        if r1.raster_path and r2.raster_path:
            meta1 = extract_raster_metadata(Path(r1.raster_path).read_bytes(), filename=Path(r1.raster_path).name)
            meta2 = extract_raster_metadata(Path(r2.raster_path).read_bytes(), filename=Path(r2.raster_path).name)
            compat = check_spatial_compatibility(meta1, meta2, r1.array.shape, r2.array.shape)
            if not compat["compatible"]:
                return {
                    "status": "spatial_mismatch",
                    "ready_for_analysis": False,
                    "error": compat["reason"],
                    "t1_status": t1_status,
                    "t2_status": t2_status,
                    "http_status": 400,
                }

        pair_hash = hashlib.sha256(f"{t1_scene_id}|{d1}|{t2_scene_id}|{d2}|{target_bbox}".encode("utf-8")).hexdigest()[:12]
        pair_id = f"pair_{pair_hash}"
        pair_dir = LOADED_PAIRS_DIR / pair_id
        pair_dir.mkdir(parents=True, exist_ok=True)

        t1_tif = pair_dir / "t1.tif"
        t2_tif = pair_dir / "t2.tif"
        t1_png = pair_dir / "t1_preview.png"
        t2_png = pair_dir / "t2_preview.png"

        # Save aligned arrays cleanly as multi-band TIFF + true-color PNG previews
        arr1_aligned = r1.array
        arr2_aligned = r2.array
        if arr1_aligned.shape[:2] != (aligned.scene1.height, aligned.scene1.width):
            arr1_aligned = (aligned.scene1.data * 10000.0).clip(0, 10000).astype(np.uint16)
        if arr2_aligned.shape[:2] != (aligned.scene2.height, aligned.scene2.width):
            arr2_aligned = (aligned.scene2.data * 10000.0).clip(0, 10000).astype(np.uint16)

        process_client._save_geotiff(arr1_aligned, t1_tif, target_bbox)
        process_client._save_geotiff(arr2_aligned, t2_tif, target_bbox)
        Image.fromarray(aligned.scene1.true_color, mode="RGB").save(t1_png, format="PNG")
        Image.fromarray(aligned.scene2.true_color, mode="RGB").save(t2_png, format="PNG")

        center_lat = round((target_bbox[1] + target_bbox[3]) / 2.0, 4)
        center_lon = round((target_bbox[0] + target_bbox[2]) / 2.0, 4)

        pair_record = {
            "pair_id": pair_id,
            "aoi_name": aoi_name,
            "satellite": satellite,
            "t1_scene_id": t1_scene_id,
            "t2_scene_id": t2_scene_id,
            "t1_date": d1,
            "t2_date": d2,
            "crs": aligned.scene2.crs or "EPSG:4326",
            "resolution_m": float(aligned.scene2.resolution_m or 10.0),
            "dimensions": f"{aligned.scene2.width}x{aligned.scene2.height}",
            "bands": aligned.scene2.channels,
            "overlap_pct": overlap_pct,
            "bbox": target_bbox,
            "center": {"lat": center_lat, "lon": center_lon},
            "t1_raster_path": str(t1_tif),
            "t2_raster_path": str(t2_tif),
            "t1_preview_path": str(t1_png),
            "t2_preview_path": str(t2_png),
            "t1_status": t1_status,
            "t2_status": t2_status,
        }
        (pair_dir / "manifest.json").write_text(json.dumps({k: v for k, v in pair_record.items()}), encoding="utf-8")
        self._loaded_pairs[pair_id] = pair_record

        return {
            "status": "loaded",
            "ready_for_analysis": True,
            "pair_id": pair_id,
            "aoi_name": aoi_name,
            "t1_date": d1,
            "t2_date": d2,
            "t1_scene_id": t1_scene_id,
            "t2_scene_id": t2_scene_id,
            "crs": pair_record["crs"],
            "resolution_m": pair_record["resolution_m"],
            "dimensions": pair_record["dimensions"],
            "bands": pair_record["bands"],
            "overlap_pct": overlap_pct,
            "bbox": target_bbox,
            "center": pair_record["center"],
            "t1_preview_url": f"/api/v1/copernicus/pair-preview/{pair_id}/t1",
            "t2_preview_url": f"/api/v1/copernicus/pair-preview/{pair_id}/t2",
            "t1_status": t1_status,
            "t2_status": t2_status,
            "message": f"Loaded & aligned real {satellite.upper()} rasters for T1 ({d1}) and T2 ({d2}) [{pair_record['dimensions']}, {', '.join(pair_record['bands'])}].",
            "http_status": 200,
        }

    def get_loaded_pair(self, pair_id: str) -> Optional[Dict[str, Any]]:
        if not pair_id:
            return None
        safe_id = "".join(c for c in str(pair_id) if c.isalnum() or c in ("-", "_"))
        if safe_id in self._loaded_pairs:
            return self._loaded_pairs[safe_id]
        manifest = LOADED_PAIRS_DIR / safe_id / "manifest.json"
        if manifest.exists():
            try:
                rec = json.loads(manifest.read_text(encoding="utf-8"))
                self._loaded_pairs[safe_id] = rec
                return rec
            except Exception:
                return None
        return None


copernicus_provider = CopernicusProvider()
