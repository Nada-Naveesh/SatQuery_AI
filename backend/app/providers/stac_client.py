"""
SatQuery AI - Copernicus STAC Catalog Client
Queries Copernicus Data Space Ecosystem STAC API for Sentinel-2 Level-2A products.
"""

import json
import logging
import urllib.request
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

from backend.app.providers.copernicus_auth import copernicus_auth
from backend.app.providers.provider_models import CopernicusScene

logger = logging.getLogger(__name__)

STAC_ENDPOINT = "https://catalogue.dataspace.copernicus.eu/stac/search"
RESTO_CATALOG_ENDPOINT = "https://catalogue.dataspace.copernicus.eu/resto/api/collections/{collection}/search.json"

COLLECTION_MAP = {
    "sentinel-2": "sentinel-2-l2a",
    "sentinel-2-l2a": "sentinel-2-l2a",
    "s2": "sentinel-2-l2a",
    "optical": "sentinel-2-l2a",
    "sentinel-1": "sentinel-1-grd",
    "sentinel-1-grd": "sentinel-1-grd",
    "s1": "sentinel-1-grd",
    "sar": "sentinel-1-grd",
}

ARCHIVE_START_YEAR = {
    "sentinel-1": 2014,
    "sentinel-2": 2015,
}


class CopernicusSTACClient:
    def __init__(self, timeout_seconds: float = 8.0):
        self.timeout = timeout_seconds

    @staticmethod
    def resolve_collection(satellite: Optional[str]) -> Tuple[str, str]:
        """Returns (canonical_satellite, stac_collection_id)."""
        key = (satellite or "sentinel-2").strip().lower()
        col = COLLECTION_MAP.get(key, "sentinel-2-l2a")
        sat = "sentinel-1" if col == "sentinel-1-grd" else "sentinel-2"
        return sat, col

    def search_scenes(
        self,
        bbox: List[float],
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        max_cloud: float = 25.0,
        limit: int = 10,
        satellite: str = "sentinel-2",
        year: Optional[int] = None,
    ) -> List[CopernicusScene]:
        """
        Executes a live query to the Copernicus CDSE STAC catalog for Sentinel-2 L2A
        or Sentinel-1 GRD scenes across supported archive years (S1 >= 2014, S2 >= 2015).
        bbox format: [min_lon, min_lat, max_lon, max_lat]
        """
        sat_name, collection_id = self.resolve_collection(satellite)
        min_year = ARCHIVE_START_YEAR[sat_name]
        cur_year = datetime.now(timezone.utc).year

        if year is not None:
            if year < min_year or year > cur_year:
                return []
            date_from = f"{year}-01-01"
            date_to = f"{year}-12-31"

        token = copernicus_auth.get_token()
        headers = {
            "User-Agent": "SatQueryAI/2.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"

        min_lon, min_lat, max_lon, max_lat = [float(v) for v in bbox]

        d_from = date_from or "2024-01-01T00:00:00Z"
        d_to = date_to or datetime.utcnow().strftime("%Y-%m-%dT23:59:59Z")
        if "T" not in d_from:
            d_from = f"{d_from}T00:00:00Z"
        if "T" not in d_to:
            d_to = f"{d_to}T23:59:59Z"

        fetch_limit = min(50, max(limit * 3, 12)) if sat_name == "sentinel-2" else limit
        stac_payload = {
            "collections": [collection_id],
            "bbox": [min_lon, min_lat, max_lon, max_lat],
            "datetime": f"{d_from}/{d_to}",
            "limit": fetch_limit,
        }

        try:
            req = urllib.request.Request(
                STAC_ENDPOINT,
                data=json.dumps(stac_payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    features = data.get("features", [])
                    scenes = self._parse_stac_features(
                        features, bbox, sat_name=sat_name, collection_id=collection_id, max_cloud=max_cloud
                    )
                    return scenes[:limit]
        except Exception as e:
            logger.debug("Copernicus STAC POST query failed (%s); attempting RESTO fallback.", e)

        resto_col = "Sentinel1" if sat_name == "sentinel-1" else "Sentinel2"
        try:
            extra = "&productType=S2MSI2A" if sat_name == "sentinel-2" else "&productType=GRD"
            resto_url = (
                RESTO_CATALOG_ENDPOINT.format(collection=resto_col)
                + f"?box={min_lon},{min_lat},{max_lon},{max_lat}"
                + f"&startDate={d_from[:10]}&completionDate={d_to[:10]}"
                + f"&maxRecords={fetch_limit}{extra}"
            )
            resto_req = urllib.request.Request(
                resto_url,
                headers={"User-Agent": "SatQueryAI/2.0", "Accept": "application/json"},
            )
            with urllib.request.urlopen(resto_req, timeout=self.timeout) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    features = data.get("features", [])
                    scenes = self._parse_resto_features(
                        features, bbox, sat_name=sat_name, collection_id=collection_id, max_cloud=max_cloud
                    )
                    return scenes[:limit]
        except Exception as e:
            logger.debug("Copernicus Resto query failed (%s).", e)

        return []

    def _parse_stac_features(
        self,
        features: List[Dict[str, Any]],
        bbox: List[float],
        sat_name: str = "sentinel-2",
        collection_id: str = "sentinel-2-l2a",
        max_cloud: float = 100.0,
    ) -> List[CopernicusScene]:
        scenes: List[CopernicusScene] = []
        has_token = copernicus_auth.has_credentials
        for f in features:
            props = f.get("properties", {})
            scene_id = f.get("id") or props.get("title") or "COPERNICUS_SCENE"
            dt_str = props.get("datetime") or props.get("start_datetime") or ""
            date = dt_str[:10] if len(dt_str) >= 10 else ""
            raw_cloud = props.get("eo:cloud_cover")
            if raw_cloud is None:
                raw_cloud = props.get("cloudCover")

            cloud_val: Optional[float] = None
            if sat_name == "sentinel-2":
                cloud_val = round(float(raw_cloud), 1) if raw_cloud is not None else None
                if cloud_val is not None and cloud_val > float(max_cloud):
                    continue

            platform = props.get("platform") or ("Sentinel-1" if sat_name == "sentinel-1" else "Sentinel-2")
            scene_bbox = f.get("bbox")
            if isinstance(scene_bbox, list) and len(scene_bbox) >= 4:
                scene_bbox = [round(float(v), 5) for v in scene_bbox[:4]]
            else:
                scene_bbox = [round(float(v), 5) for v in bbox]

            assets = f.get("assets", {})
            quicklook = (
                assets.get("thumbnail", {}).get("href")
                or assets.get("overview", {}).get("href")
                or assets.get("visual", {}).get("href")
                or ""
            )
            product_href = assets.get("Product", {}).get("href") or ""
            bands = ["VV", "VH"] if sat_name == "sentinel-1" else ["B02", "B03", "B04", "B08", "B11", "SCL"]
            proc_level = "GRD (C-band SAR)" if sat_name == "sentinel-1" else "L2A (BOA Reflectance)"
            warnings = []
            if cloud_val is not None and cloud_val > 20.0:
                warnings.append(f"Cloud cover is {cloud_val:.1f}%")

            scenes.append(CopernicusScene(
                id=scene_id,
                date=date or "Unknown",
                cloud_cover=cloud_val,
                platform=str(platform),
                satellite=sat_name,
                collection=collection_id,
                processing_level=proc_level,
                footprint=f.get("geometry"),
                quicklook_url=quicklook,
                available_bands=bands,
                valid_for_comparison=(cloud_val is None or cloud_val <= 30.0),
                warnings=warnings,
                bbox=scene_bbox,
                bbox_display=f"[{scene_bbox[1]:.2f}° N, {scene_bbox[0]:.2f}° E] to [{scene_bbox[3]:.2f}° N, {scene_bbox[2]:.2f}° E]",
                pixel_retrieval_supported=True,
                data_access={
                    "provider": "Open Sentinel-2 L2A COG (AWS/Element84) + CDSE STAC" if sat_name == "sentinel-2" else "Open Sentinel-1 RTC COG (Planetary Computer) + CDSE STAC",
                    "product_download_url": product_href,
                    "requires_copernicus_oauth": False,
                    "pixel_retrieval_ready": True,
                    "metadata_only_notice": (
                        "Public 10m Sentinel-2 L2A COG bands (B02, B03, B04, B08) available without OAuth."
                        if sat_name == "sentinel-2"
                        else "Public Sentinel-1 RTC SAR bands (VV, VH) available without OAuth."
                    ),
                }
            ))
        return scenes

    def _parse_resto_features(
        self,
        features: List[Dict[str, Any]],
        bbox: List[float],
        sat_name: str = "sentinel-2",
        collection_id: str = "sentinel-2-l2a",
        max_cloud: float = 100.0,
    ) -> List[CopernicusScene]:
        scenes: List[CopernicusScene] = []
        has_token = copernicus_auth.has_credentials
        for f in features:
            props = f.get("properties", {})
            scene_id = props.get("title") or f.get("id") or "COPERNICUS_SCENE"
            dt_str = props.get("startDate") or ""
            date = dt_str[:10] if len(dt_str) >= 10 else "Unknown"
            raw_cloud = props.get("cloudCover")
            cloud_val = round(float(raw_cloud), 1) if (sat_name == "sentinel-2" and raw_cloud is not None) else None
            if cloud_val is not None and cloud_val > float(max_cloud):
                continue
            quicklook = props.get("quicklook") or props.get("thumbnail") or ""
            scenes.append(CopernicusScene(
                id=scene_id,
                date=date,
                cloud_cover=cloud_val,
                platform=props.get("platform") or ("Sentinel-1" if sat_name == "sentinel-1" else "Sentinel-2"),
                satellite=sat_name,
                collection=collection_id,
                processing_level="GRD (C-band SAR)" if sat_name == "sentinel-1" else "L2A (BOA Reflectance)",
                footprint=f.get("geometry"),
                quicklook_url=quicklook,
                bbox=[round(float(v), 5) for v in bbox[:4]],
                valid_for_comparison=(cloud_val is None or cloud_val <= 30.0),
                warnings=[f"Cloud cover is {cloud_val:.1f}%"] if (cloud_val is not None and cloud_val > 20.0) else [],
                pixel_retrieval_supported=True,
                data_access={
                    "provider": "Open Sentinel-2 L2A COG (AWS/Element84) + CDSE Resto" if sat_name == "sentinel-2" else "Open Sentinel-1 RTC COG (Planetary Computer) + CDSE Resto",
                    "requires_copernicus_oauth": False,
                    "pixel_retrieval_ready": True,
                }
            ))
        return scenes


stac_client = CopernicusSTACClient()
