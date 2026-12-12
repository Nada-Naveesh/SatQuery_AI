"""
SatQuery AI - Copernicus Sentinel Hub Process API Raster Retrieval Client
Retrieves calibrated multi-band Sentinel-2 L2A (B02, B03, B04, B08) and Sentinel-1 GRD (VV, VH)
rasters as georeferenced TIFFs via CDSE OAuth2 authentication, caches them on disk,
handles expired tokens cleanly, and renders contrast-stretched display previews.
"""

import hashlib
import io
import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional
import numpy as np
from PIL import Image, TiffImagePlugin

try:
    import tifffile
    HAS_TIFFFILE = True
except ImportError:
    tifffile = None
    HAS_TIFFFILE = False

from backend.app.config import settings
from backend.app.providers.copernicus_auth import copernicus_auth
from backend.app.providers.open_cog_client import open_cog_client

logger = logging.getLogger(__name__)

SENTINEL_HUB_ENDPOINT = "https://sh.dataspace.copernicus.eu/api/v1/process"
PROCESS_CACHE_DIR = settings.DATA_DIR / "copernicus_cache" / "process_rasters"
PROCESS_CACHE_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class RasterFetchResult:
    success: bool
    array: Optional[np.ndarray] = None
    raster_path: Optional[str] = None
    preview_path: Optional[str] = None
    bands: List[str] = field(default_factory=list)
    crs: str = "EPSG:4326"
    bbox: Optional[List[float]] = None
    resolution_m: float = 10.0
    source: str = "none"
    error: Optional[str] = None
    auth_required: bool = False
    http_status: Optional[int] = None


def _render_true_color_png(arr: np.ndarray, out_png: Path) -> None:
    """Renders an RGB PNG preview strictly for browser visualization from a real raster array."""
    if arr.ndim == 2:
        vis = np.stack([arr, arr, arr], axis=-1)
    elif arr.shape[2] >= 4 and arr.dtype in (np.uint16, np.int16):
        # Cached 4-band Sentinel-2 order: [B02, B03, B04, B08] scaled 0..10000
        rgb = np.stack([arr[:, :, 2], arr[:, :, 1], arr[:, :, 0]], axis=-1).astype(np.float32)
        vis = np.clip((rgb / 3500.0) * 255.0, 0, 255).astype(np.uint8)
    elif arr.shape[2] >= 3 and arr.dtype in (np.uint16, np.int16):
        vis = np.clip((arr[:, :, :3].astype(np.float32) / 3500.0) * 255.0, 0, 255).astype(np.uint8)
    elif arr.shape[2] == 2 and arr.dtype in (np.uint16, np.int16):
        vv = np.clip((arr[:, :, 0].astype(np.float32) / 10000.0) * 255.0, 0, 255).astype(np.uint8)
        vh = np.clip((arr[:, :, 1].astype(np.float32) / 10000.0) * 255.0, 0, 255).astype(np.uint8)
        vis = np.stack([vv, vh, vv], axis=-1)
    elif arr.shape[2] == 2:
        vv = np.clip(arr[:, :, 0].astype(np.float32), 0, 255).astype(np.uint8)
        vis = np.stack([vv, vv, vv], axis=-1)
    else:
        vis = np.clip(arr[:, :, :3], 0, 255).astype(np.uint8)
    Image.fromarray(vis, mode="RGB").save(out_png, format="PNG")


class CopernicusProcessClient:
    def __init__(self, timeout_seconds: float = 30.0):
        self.timeout = timeout_seconds

    def has_process_api_access(self, satellite: str = "sentinel-2") -> bool:
        if copernicus_auth.has_credentials and copernicus_auth.get_token() is not None:
            return True
        return True  # Open Sentinel-2 L2A & Sentinel-1 RTC COG archives available without credentials

    def _build_evalscript(self, sat_norm: str) -> str:
        if sat_norm == "sentinel-1":
            return (
                "//VERSION=3\n"
                "function setup() {\n"
                "  return {\n"
                "    input: [{ bands: ['VV', 'VH', 'dataMask'] }],\n"
                "    output: { bands: 3, sampleType: 'UINT16' }\n"
                "  };\n"
                "}\n"
                "function evaluatePixel(s) {\n"
                "  if (s.dataMask === 0) return [0, 0, 0];\n"
                "  return [Math.round(Math.min(1, Math.sqrt(Math.max(0, s.VV)) * 2.2) * 10000), "
                "Math.round(Math.min(1, Math.sqrt(Math.max(0, s.VH)) * 3.0) * 10000), 10000];\n"
                "}"
            )
        return (
            "//VERSION=3\n"
            "function setup() {\n"
            "  return {\n"
            "    input: [{ bands: ['B02', 'B03', 'B04', 'B08', 'dataMask'], units: 'REFLECTANCE' }],\n"
            "    output: { bands: 5, sampleType: 'UINT16' }\n"
            "  };\n"
            "}\n"
            "function evaluatePixel(s) {\n"
            "  if (s.dataMask === 0) return [0, 0, 0, 0, 0];\n"
            "  return [\n"
            "    Math.round(Math.max(0, Math.min(1, s.B02)) * 10000),\n"
            "    Math.round(Math.max(0, Math.min(1, s.B03)) * 10000),\n"
            "    Math.round(Math.max(0, Math.min(1, s.B04)) * 10000),\n"
            "    Math.round(Math.max(0, Math.min(1, s.B08)) * 10000),\n"
            "    1\n"
            "  ];\n"
            "}"
        )

    def _save_geotiff(self, arr: np.ndarray, out_tif: Path, bbox: List[float]) -> None:
        min_lon, min_lat, max_lon, max_lat = [float(v) for v in bbox]
        h, w = arr.shape[:2]
        scale_x = (max_lon - min_lon) / max(w, 1)
        scale_y = (max_lat - min_lat) / max(h, 1)
        extratags = [
            (33550, "d", 3, (scale_x, scale_y, 0.0), False),
            (33922, "d", 6, (0.0, 0.0, 0.0, min_lon, max_lat, 0.0), False),
            (34735, "H", 12, (1, 1, 0, 2, 1024, 0, 1, 2, 2048, 0, 1, 4326), False),
        ]
        if HAS_TIFFFILE:
            write_kwargs = {"extratags": extratags}
            if arr.ndim == 3 and arr.shape[2] == 2:
                write_kwargs["photometric"] = "minisblack"
                write_kwargs["planarconfig"] = "contig"
            elif arr.ndim == 3 and arr.shape[2] >= 4:
                write_kwargs["photometric"] = "rgb" if arr.shape[2] == 3 else "minisblack"
                write_kwargs["planarconfig"] = "contig"
            tifffile.imwrite(str(out_tif), arr, **write_kwargs)
        else:
            ifd = TiffImagePlugin.ImageFileDirectory_v2()
            ifd[33550] = (scale_x, scale_y, 0.0)
            ifd[33922] = (0.0, 0.0, 0.0, min_lon, max_lat, 0.0)
            ifd[34735] = (1, 1, 0, 2, 1024, 0, 1, 2, 2048, 0, 1, 4326)
            vis = np.clip((arr[:, :, :3].astype(np.float32) / 3500.0) * 255.0, 0, 255).astype(np.uint8)
            Image.fromarray(vis).save(out_tif, format="TIFF", tiffinfo=ifd)

    def fetch_scene_raster(
        self,
        scene_id: str,
        bbox: List[float],
        date: Optional[str] = None,
        satellite: str = "sentinel-2",
        width: int = 512,
        height: int = 512,
        use_cache: bool = True,
    ) -> RasterFetchResult:
        """
        Retrieves genuine Sentinel-2 (B02, B03, B04, B08) or Sentinel-1 (VV, VH) satellite raster
        pixels from CDSE Sentinel Hub Process API. Caches GeoTIFF on disk cleanly.
        """
        if not bbox or len(bbox) != 4:
            return RasterFetchResult(success=False, error="Invalid geographic bounding box for raster retrieval.")
        if not date:
            return RasterFetchResult(success=False, error=f"Missing acquisition date for scene '{scene_id}'.")

        sat_norm = "sentinel-1" if "1" in str(satellite).lower() else "sentinel-2"
        bands = ["VV", "VH"] if sat_norm == "sentinel-1" else ["B02", "B03", "B04", "B08"]
        dt = str(date)[:10]
        bbox_key = hashlib.sha256(f"{scene_id}|{dt}|{sat_norm}|{bbox}|{width}x{height}".encode("utf-8")).hexdigest()[:12]
        safe_id = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in str(scene_id))[:64]
        cached_tif = PROCESS_CACHE_DIR / f"{safe_id}_{dt}_{bbox_key}.tif"
        cached_png = PROCESS_CACHE_DIR / f"{safe_id}_{dt}_{bbox_key}_preview.png"

        if use_cache and cached_tif.exists() and cached_png.exists() and HAS_TIFFFILE:
            try:
                arr = tifffile.imread(str(cached_tif))
                if arr.ndim == 3 and arr.shape[0] > 16 and np.any(arr > 0):
                    return RasterFetchResult(
                        success=True,
                        array=arr,
                        raster_path=str(cached_tif),
                        preview_path=str(cached_png),
                        bands=bands,
                        crs="EPSG:4326",
                        bbox=[float(v) for v in bbox],
                        resolution_m=10.0,
                        source="cdse_process_api_cache",
                    )
            except Exception:
                pass

        token = copernicus_auth.get_token()
        if not token:
            if sat_norm == "sentinel-2":
                arr_cog, cog_info, cog_err = open_cog_client.fetch_sentinel2_4band(
                    bbox=bbox,
                    date_str=dt,
                    width=width,
                    height=height,
                )
                if arr_cog is not None:
                    self._save_geotiff(arr_cog, cached_tif, [float(v) for v in bbox])
                    _render_true_color_png(arr_cog, cached_png)
                    cog_crs = cog_info.split("|")[-1] if cog_info and "|" in cog_info else "EPSG:4326"
                    src_tag = cog_info.split(":")[0] if cog_info and ":" in cog_info else "earth_search_open_cog"
                    return RasterFetchResult(
                        success=True,
                        array=arr_cog,
                        raster_path=str(cached_tif),
                        preview_path=str(cached_png),
                        bands=["B02", "B03", "B04", "B08"],
                        crs=cog_crs,
                        bbox=[float(v) for v in bbox],
                        resolution_m=10.0,
                        source=src_tag,
                    )
                return RasterFetchResult(
                    success=False,
                    auth_required=False,
                    error=cog_err or f"Open Sentinel-2 COG unavailable for {dt}; configure CDSE OAuth credentials for Process API fallback.",
                )

            arr_sar, sar_info, sar_err = open_cog_client.fetch_sentinel1_sar(
                bbox=bbox,
                date_str=dt,
                width=width,
                height=height,
            )
            if arr_sar is not None:
                self._save_geotiff(arr_sar, cached_tif, [float(v) for v in bbox])
                _render_true_color_png(arr_sar, cached_png)
                sar_crs = sar_info.split("|")[-1] if sar_info and "|" in sar_info else "EPSG:4326"
                return RasterFetchResult(
                    success=True,
                    array=arr_sar,
                    raster_path=str(cached_tif),
                    preview_path=str(cached_png),
                    bands=["VV", "VH"],
                    crs=sar_crs,
                    bbox=[float(v) for v in bbox],
                    resolution_m=10.0,
                    source="planetary_computer_s1_rtc",
                )

            return RasterFetchResult(
                success=False,
                auth_required=False,
                error=sar_err or "Sentinel-1 SAR open COG unavailable for this date; configure CDSE OAuth credentials in .env for Process API fallback.",
            )

        data_type = "sentinel-1-grd" if sat_norm == "sentinel-1" else "sentinel-2-l2a"
        payload = {
            "input": {
                "bounds": {
                    "bbox": [float(b) for b in bbox],
                    "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"},
                },
                "data": [{
                    "type": data_type,
                    "dataFilter": {
                        "timeRange": {"from": f"{dt}T00:00:00Z", "to": f"{dt}T23:59:59Z"}
                    },
                }],
            },
            "output": {
                "width": int(width),
                "height": int(height),
                "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}],
            },
            "evalscript": self._build_evalscript(sat_norm),
        }
        body = json.dumps(payload).encode("utf-8")

        raw_tiff_bytes: Optional[bytes] = None
        last_err = None
        last_status = None
        for attempt in range(2):
            if attempt == 1:
                copernicus_auth.invalidate()
                token = copernicus_auth.get_token(force_refresh=True)
                if not token:
                    break
            try:
                req = urllib.request.Request(
                    SENTINEL_HUB_ENDPOINT,
                    data=body,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                        "Accept": "image/tiff",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    last_status = resp.status
                    if resp.status == 200:
                        raw_tiff_bytes = resp.read()
                        break
            except urllib.error.HTTPError as herr:
                last_status = herr.code
                detail = ""
                try:
                    detail = herr.read().decode("utf-8", errors="ignore")[:240]
                except Exception:
                    pass
                last_err = f"Sentinel Hub Process API HTTP {herr.code}: {detail or herr.reason}"
                if herr.code == 401 and attempt == 0:
                    logger.info("CDSE token rejected (401); refreshing OAuth token and retrying...")
                    continue
                break
            except Exception as err:
                last_err = f"Sentinel Hub Process API request failed: {err}"
                break

        if not raw_tiff_bytes:
            return RasterFetchResult(
                success=False,
                auth_required=(last_status in (401, 403)),
                http_status=last_status,
                error=last_err or f"No pixel payload returned for scene '{scene_id}' on {dt}.",
            )

        try:
            if HAS_TIFFFILE:
                arr = tifffile.imread(io.BytesIO(raw_tiff_bytes))
            else:
                arr = np.array(Image.open(io.BytesIO(raw_tiff_bytes)))
        except Exception as dec_err:
            return RasterFetchResult(
                success=False,
                error=f"Downloaded TIFF could not be decoded for '{scene_id}': {dec_err}",
            )

        # Strip explicit dataMask channel (5th band S2 / 3rd band S1) after verifying valid pixels
        if sat_norm == "sentinel-2" and arr.ndim == 3 and arr.shape[2] >= 5:
            valid_mask = arr[:, :, 4] > 0
            arr_bands = arr[:, :, :4].astype(np.uint16)
        elif sat_norm == "sentinel-1" and arr.ndim == 3 and arr.shape[2] >= 3:
            valid_mask = arr[:, :, 2] > 0
            arr_bands = arr[:, :, :2].astype(np.uint16)
        else:
            valid_mask = np.any(arr > 0, axis=-1) if arr.ndim == 3 else (arr > 0)
            arr_bands = arr

        if not np.any(valid_mask) or not np.any(arr_bands > 0):
            return RasterFetchResult(
                success=False,
                error=f"Scene '{scene_id}' ({dt}) returned zero valid pixels over the requested AOI bounding box.",
            )

        self._save_geotiff(arr_bands, cached_tif, [float(v) for v in bbox])
        _render_true_color_png(arr_bands, cached_png)

        return RasterFetchResult(
            success=True,
            array=arr_bands,
            raster_path=str(cached_tif),
            preview_path=str(cached_png),
            bands=bands,
            crs="EPSG:4326",
            bbox=[float(v) for v in bbox],
            resolution_m=10.0,
            source="cdse_process_api",
        )

    def fetch_scene_image(
        self,
        scene_id: str,
        bbox: List[float],
        date: Optional[str] = None,
        satellite: str = "sentinel-2",
        width: int = 512,
        height: int = 512,
    ) -> Optional[np.ndarray]:
        """Backwards-compatible wrapper returning the raster array or None."""
        res = self.fetch_scene_raster(
            scene_id=scene_id,
            bbox=bbox,
            date=date,
            satellite=satellite,
            width=width,
            height=height,
        )
        return res.array if res.success else None


process_client = CopernicusProcessClient()
