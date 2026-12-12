"""
SatQuery AI - Open-Access Sentinel-2 L2A Cloud-Optimized GeoTIFF (COG) Client
Retrieves genuine 10m ESA Sentinel-2 L2A bands [B02 (Blue), B03 (Green), B04 (Red), B08 (NIR)]
via persistent HTTP/1.1 Keep-Alive Range requests (minimizing DNS lookups) with retry backoff:
  1. Element 84 Earth Search / AWS Open Data (sentinel-cogs, 16-bit DEFLATE)
  2. Microsoft Planetary Computer Open STAC + Public SAS signing (when imagecodecs is installed)
No credentials required and never substitutes thumbnails or fake imagery.
"""

import importlib.util
import io
import json
import logging
import math
import time
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import httpx
import numpy as np
import tifffile
from PIL import Image

logger = logging.getLogger(__name__)

EARTH_SEARCH_STAC_URL = "https://earth-search.aws.element84.com/v1/search"
PLANETARY_COMPUTER_STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
PLANETARY_COMPUTER_SAS_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel-2-l2a"
HAS_IMAGECODECS = importlib.util.find_spec("imagecodecs") is not None


def latlon_to_utm(lat: float, lon: float, zone: int, northern: bool = True) -> Tuple[float, float]:
    """Converts WGS84 (lat, lon) in degrees to UTM (easting, northing) in meters."""
    a = 6378137.0
    f = 1.0 / 298.257223563
    k0 = 0.9996
    e2 = f * (2.0 - f)
    ep2 = e2 / (1.0 - e2)

    lat_rad = math.radians(lat)
    lon_rad = math.radians(lon)
    lon0_rad = math.radians((zone - 1) * 6 - 180 + 3)

    sin_lat = math.sin(lat_rad)
    cos_lat = math.cos(lat_rad)
    tan_lat = math.tan(lat_rad)

    N = a / math.sqrt(1.0 - e2 * sin_lat * sin_lat)
    T = tan_lat * tan_lat
    C = ep2 * cos_lat * cos_lat
    A = cos_lat * (lon_rad - lon0_rad)

    M = a * (
        (1.0 - e2 / 4.0 - 3.0 * e2 ** 2 / 64.0 - 5.0 * e2 ** 3 / 256.0) * lat_rad
        - (3.0 * e2 / 8.0 + 3.0 * e2 ** 2 / 32.0 + 45.0 * e2 ** 3 / 1024.0) * math.sin(2.0 * lat_rad)
        + (15.0 * e2 ** 2 / 256.0 + 45.0 * e2 ** 3 / 1024.0) * math.sin(4.0 * lat_rad)
        - (35.0 * e2 ** 3 / 3072.0) * math.sin(6.0 * lat_rad)
    )

    easting = 500000.0 + k0 * N * (
        A
        + (1.0 - T + C) * (A ** 3) / 6.0
        + (5.0 - 18.0 * T + T * T + 72.0 * C - 58.0 * ep2) * (A ** 5) / 120.0
    )
    northing = k0 * (
        M
        + N * tan_lat * (
            A * A / 2.0
            + (5.0 - T + 9.0 * C + 4.0 * C * C) * (A ** 4) / 24.0
            + (61.0 - 58.0 * T + T * T + 600.0 * C - 330.0 * ep2) * (A ** 6) / 720.0
        )
    )
    if not northern:
        northing += 10000000.0
    return easting, northing


def _extract_epsg_from_geokeys(geokeys: Any) -> Optional[int]:
    if not geokeys or len(geokeys) < 4:
        return None
    n_keys = int(geokeys[3])
    for i in range(n_keys):
        base = 4 + i * 4
        if base + 3 >= len(geokeys):
            break
        key_id, loc, _, val = int(geokeys[base]), int(geokeys[base + 1]), int(geokeys[base + 2]), int(geokeys[base + 3])
        if key_id == 3072 and loc == 0 and val > 0:
            return val
        if key_id == 2048 and loc == 0 and val > 0:
            return val
    return None


def _request_with_retry(
    client: httpx.Client,
    method: str,
    url: str,
    headers: Optional[Dict[str, str]] = None,
    json_body: Optional[Dict[str, Any]] = None,
    attempts: int = 3,
) -> bytes:
    """Executes HTTP request over keep-alive client with retry backoff on transient network/DNS errors."""
    last_exc: Optional[Exception] = None
    for idx in range(attempts):
        try:
            resp = client.request(method, url, headers=headers, json=json_body)
            resp.raise_for_status()
            return resp.content
        except Exception as exc:
            last_exc = exc
            if idx < attempts - 1:
                time.sleep(0.6 * (idx + 1))
    assert last_exc is not None
    raise last_exc


def _decode_cog_tile(page: Any, raw_bytes: bytes, tile_idx: int, tl: int, tw: int) -> np.ndarray:
    """Decodes either standard uint16 DEFLATE tiles or float32 Predictor=3 DEFLATE tiles without extra libs."""
    if int(getattr(page, "predictor", 1)) == 3 and page.dtype == np.float32:
        decompressed = zlib.decompress(raw_bytes)
        expected = tl * tw * 4
        if len(decompressed) == expected:
            b = np.cumsum(np.frombuffer(decompressed, dtype=np.uint8).reshape(tl, tw * 4), axis=1, dtype=np.uint8)
            tmp = np.empty((tl, tw, 4), dtype=np.uint8)
            for k in range(4):
                tmp[:, :, k] = b[:, (3 - k) * tw : (4 - k) * tw]
            return tmp.view("<f4").squeeze()
    decoded = page.decode(raw_bytes, tile_idx)[0]
    return np.squeeze(decoded)


def _read_cog_band_window(
    client: httpx.Client,
    url: str,
    bbox_lonlat: List[float],
    out_width: int = 512,
    out_height: int = 512,
    is_sar_float: bool = False,
) -> Tuple[Optional[np.ndarray], Optional[str], Optional[str]]:
    """
    Reads only the COG tiles covering bbox_lonlat ([min_lon, min_lat, max_lon, max_lat])
    using a persistent keep-alive HTTP client and resizes precisely to (out_height, out_width).
    """
    hdr_bytes = _request_with_retry(client, "GET", url, headers={"Range": "bytes=0-131071"})
    try:
        tf = tifffile.TiffFile(io.BytesIO(hdr_bytes))
        page = tf.pages[0]
        _ = page.dataoffsets
    except Exception:
        hdr_bytes = _request_with_retry(client, "GET", url, headers={"Range": "bytes=0-262143"})
        tf = tifffile.TiffFile(io.BytesIO(hdr_bytes))
        page = tf.pages[0]

    h0, w0 = page.shape[:2]
    scale_tag = page.tags.get(33550)
    tie_tag = page.tags.get(33922)
    geokey_tag = page.tags.get(34735)
    if not scale_tag or not tie_tag:
        return None, None, "COG missing ModelPixelScale or ModelTiepoint tags."

    sx0, sy0 = float(scale_tag.value[0]), float(scale_tag.value[1])
    ox, oy = float(tie_tag.value[3]), float(tie_tag.value[4])
    epsg = _extract_epsg_from_geokeys(geokey_tag.value if geokey_tag else None) or 4326

    # Pick overview level 1 when AOI spans >900 native pixels and we output <=512px
    min_lon, min_lat, max_lon, max_lat = [float(v) for v in bbox_lonlat]
    est_px_w = abs(max_lon - min_lon) * 111320.0 / max(sx0, 1.0)
    if est_px_w > 900 and out_width <= 512 and len(tf.pages) > 1 and tf.pages[1].is_tiled:
        ov_page = tf.pages[1]
        h_img, w_img = ov_page.shape[:2]
        if h_img >= 1024 and w_img >= 1024:
            page = ov_page
            sx = sx0 * (w0 / float(w_img))
            sy = sy0 * (h0 / float(h_img))
        else:
            h_img, w_img = h0, w0
            sx, sy = sx0, sy0
    else:
        h_img, w_img = h0, w0
        sx, sy = sx0, sy0

    tw = int(page.tilewidth or w_img)
    tl = int(page.tilelength or h_img)

    if 32601 <= epsg <= 32660 or 32701 <= epsg <= 32760:
        zone = epsg % 100
        northern = (epsg // 100 == 326)
        corners = [
            latlon_to_utm(min_lat, min_lon, zone, northern),
            latlon_to_utm(min_lat, max_lon, zone, northern),
            latlon_to_utm(max_lat, min_lon, zone, northern),
            latlon_to_utm(max_lat, max_lon, zone, northern),
        ]
        px_min = min(c[0] for c in corners)
        px_max = max(c[0] for c in corners)
        py_min = min(c[1] for c in corners)
        py_max = max(c[1] for c in corners)
        crs_str = f"EPSG:{epsg}"
    else:
        px_min, px_max, py_min, py_max = min_lon, max_lon, min_lat, max_lat
        crs_str = f"EPSG:{epsg}"

    c0 = max(0, int(math.floor((px_min - ox) / sx)))
    c1 = min(w_img, int(math.ceil((px_max - ox) / sx)))
    r0 = max(0, int(math.floor((oy - py_max) / sy)))
    r1 = min(h_img, int(math.ceil((oy - py_min) / sy)))

    if c1 <= c0 + 16 or r1 <= r0 + 16:
        return None, crs_str, "Requested AOI bounding box falls outside this COG tile footprint."

    max_span = 2048
    if (c1 - c0) > max_span:
        mid_c = (c0 + c1) // 2
        c0 = max(0, mid_c - max_span // 2)
        c1 = min(w_img, c0 + max_span)
    if (r1 - r0) > max_span:
        mid_r = (r0 + r1) // 2
        r0 = max(0, mid_r - max_span // 2)
        r1 = min(h_img, r0 + max_span)

    n_tile_cols = max(1, math.ceil(w_img / tw))
    tc0, tc1 = c0 // tw, (c1 - 1) // tw
    tr0, tr1 = r0 // tl, (r1 - 1) // tl

    crop_h = r1 - r0
    crop_w = c1 - c0
    buf_dtype = np.float32 if is_sar_float else np.uint16
    out_buf = np.zeros((crop_h, crop_w), dtype=buf_dtype)

    offsets = page.dataoffsets
    counts = page.databytecounts

    def _fetch_tile(tr_tc: Tuple[int, int]) -> Tuple[int, int, np.ndarray]:
        tr, tc = tr_tc
        t_idx = tr * n_tile_cols + tc
        off = int(offsets[t_idx])
        bc = int(counts[t_idx])
        if bc <= 0:
            return tr, tc, np.zeros((tl, tw), dtype=buf_dtype)
        raw = _request_with_retry(client, "GET", url, headers={"Range": f"bytes={off}-{off + bc - 1}"})
        arr2d = _decode_cog_tile(page, raw, t_idx, tl, tw)
        return tr, tc, arr2d

    tile_coords = [(tr, tc) for tr in range(tr0, tr1 + 1) for tc in range(tc0, tc1 + 1)]
    with ThreadPoolExecutor(max_workers=min(2, max(1, len(tile_coords)))) as pool:
        tiles = list(pool.map(_fetch_tile, tile_coords))

    for tr, tc, tile_arr in tiles:
        t_r_start = tr * tl
        t_c_start = tc * tw
        ov_r0 = max(r0, t_r_start)
        ov_r1 = min(r1, t_r_start + tile_arr.shape[0])
        ov_c0 = max(c0, t_c_start)
        ov_c1 = min(c1, t_c_start + tile_arr.shape[1])
        if ov_r1 > ov_r0 and ov_c1 > ov_c0:
            out_buf[ov_r0 - r0 : ov_r1 - r0, ov_c0 - c0 : ov_c1 - c0] = tile_arr[
                ov_r0 - t_r_start : ov_r1 - t_r_start,
                ov_c0 - t_c_start : ov_c1 - t_c_start,
            ]

    if is_sar_float:
        valid = np.isfinite(out_buf) & (out_buf > -100.0) & (out_buf >= 0.0)
        if not np.any(valid):
            return None, crs_str, "Decoded Sentinel-1 SAR window contains only nodata pixels."
        clean = np.where(valid, out_buf, 0.0).astype(np.float32)
        resized = Image.fromarray(clean, mode="F").resize((out_width, out_height), Image.BILINEAR)
        arr_f = np.array(resized, dtype=np.float32)
        # Convert linear gamma0 SAR backscatter to scaled uint16 amplitude [0..10000]
        arr_out = np.clip(np.round(np.sqrt(np.maximum(0.0, arr_f)) * 22000.0 / 2.2 * 0.65), 0, 10000).astype(np.uint16)
        return arr_out, crs_str, None

    if not np.any(out_buf > 0):
        return None, crs_str, "Decoded COG window contains zero reflectance pixels (no swath data at AOI)."

    resized = Image.fromarray(out_buf.astype(np.float32), mode="F").resize((out_width, out_height), Image.BILINEAR)
    arr_out = np.clip(np.round(np.array(resized, dtype=np.float32)), 0, 10000).astype(np.uint16)
    return arr_out, crs_str, None


class OpenSentinel2COGClient:
    """Fetches public Sentinel-2 L2A B02/B03/B04/B08 COGs via persistent HTTP keep-alive connections."""

    def __init__(self, timeout_seconds: float = 20.0):
        self.timeout = timeout_seconds

    def _new_client(self) -> httpx.Client:
        return httpx.Client(
            timeout=self.timeout,
            headers={"User-Agent": "SatQueryAI-OpenCOG/2.0"},
            limits=httpx.Limits(max_keepalive_connections=4, max_connections=4),
            follow_redirects=True,
        )

    def _search_stac_endpoint(self, client: httpx.Client, stac_url: str, bbox: List[float], date_str: str) -> List[Dict[str, Any]]:
        dt = str(date_str)[:10]
        dt_obj = datetime.strptime(dt, "%Y-%m-%d")

        for day_pad in (0, 1):
            d_start = (dt_obj - timedelta(days=day_pad)).strftime("%Y-%m-%dT00:00:00Z")
            d_end = (dt_obj + timedelta(days=day_pad)).strftime("%Y-%m-%dT23:59:59Z")
            payload = {
                "collections": ["sentinel-2-l2a"],
                "bbox": [float(b) for b in bbox],
                "datetime": f"{d_start}/{d_end}",
                "limit": 6,
            }
            raw = _request_with_retry(client, "POST", stac_url, json_body=payload)
            feats = json.loads(raw.decode("utf-8")).get("features", [])
            if feats:
                feats.sort(
                    key=lambda f: (
                        0 if str(f.get("properties", {}).get("datetime", "")).startswith(dt) else 1,
                        float(f.get("properties", {}).get("eo:cloud_cover", 50.0)),
                    )
                )
                return feats
        return []

    def _fetch_from_earth_search(
        self, client: httpx.Client, bbox: List[float], date_str: str, width: int, height: int
    ) -> Tuple[Optional[np.ndarray], Optional[str], Optional[str]]:
        try:
            features = self._search_stac_endpoint(client, EARTH_SEARCH_STAC_URL, bbox, date_str)
        except Exception as err:
            return None, None, f"Element 84 Earth Search query failed (check internet/DNS): {err}"

        if not features:
            return None, None, f"No Sentinel-2 L2A COG on Earth Search for {date_str}."

        last_err = None
        for feat in features[:3]:
            assets = feat.get("assets", {})
            urls = [assets.get(k, {}).get("href") for k in ("blue", "green", "red", "nir")]
            if not all(urls):
                last_err = f"Earth Search feature {feat.get('id')} missing B02/B03/B04/B08 assets."
                continue
            try:
                bands = []
                crs_detected = "EPSG:4326"
                for u in urls:
                    arr2d, crs_str, err = _read_cog_band_window(client, u, bbox, out_width=width, out_height=height)
                    if arr2d is None:
                        raise RuntimeError(err or "COG band window empty.")
                    if crs_str:
                        crs_detected = crs_str
                    bands.append(arr2d)
                return np.stack(bands, axis=-1), f"earth_search_cog:{feat.get('id')}|{crs_detected}", None
            except Exception as err:
                last_err = f"Earth Search COG read failed for {feat.get('id')}: {err}"
        return None, None, last_err

    def _fetch_from_planetary_computer(
        self, client: httpx.Client, bbox: List[float], date_str: str, width: int, height: int
    ) -> Tuple[Optional[np.ndarray], Optional[str], Optional[str]]:
        if not HAS_IMAGECODECS:
            return None, None, "Planetary Computer failover skipped (imagecodecs unavailable)."
        try:
            features = self._search_stac_endpoint(client, PLANETARY_COMPUTER_STAC_URL, bbox, date_str)
            if not features:
                return None, None, f"No Sentinel-2 L2A COG on Planetary Computer for {date_str}."
            sas_raw = _request_with_retry(client, "GET", PLANETARY_COMPUTER_SAS_URL)
            sas_token = json.loads(sas_raw.decode("utf-8")).get("token", "")
        except Exception as err:
            return None, None, f"Planetary Computer STAC query failed: {err}"

        last_err = None
        for feat in features[:3]:
            assets = feat.get("assets", {})
            raw_urls = [assets.get(k, {}).get("href") for k in ("B02", "B03", "B04", "B08")]
            if not all(raw_urls):
                continue
            signed_urls = [f"{u}{'&' if '?' in u else '?'}{sas_token}" if sas_token else u for u in raw_urls]
            try:
                bands = []
                crs_detected = "EPSG:4326"
                for u in signed_urls:
                    arr2d, crs_str, err = _read_cog_band_window(client, u, bbox, out_width=width, out_height=height)
                    if arr2d is None:
                        raise RuntimeError(err or "COG band window empty.")
                    if crs_str:
                        crs_detected = crs_str
                    bands.append(arr2d)
                return np.stack(bands, axis=-1), f"planetary_computer_cog:{feat.get('id')}|{crs_detected}", None
            except Exception as err:
                last_err = f"Planetary Computer COG read failed for {feat.get('id')}: {err}"
        return None, None, last_err

    def fetch_sentinel2_4band(
        self,
        bbox: List[float],
        date_str: str,
        width: int = 512,
        height: int = 512,
    ) -> Tuple[Optional[np.ndarray], Optional[str], Optional[str]]:
        """
        Downloads [B02, B03, B04, B08] uint16 raster window over a single keep-alive HTTP session.
        """
        with self._new_client() as client:
            arr, info, err1 = self._fetch_from_earth_search(client, bbox, date_str, width, height)
            if arr is not None:
                return arr, info, None

            if HAS_IMAGECODECS:
                arr2, info2, err2 = self._fetch_from_planetary_computer(client, bbox, date_str, width, height)
                if arr2 is not None:
                    return arr2, info2, None
                return None, None, f"{err1} | Failover: {err2}"

            return None, None, err1

    def fetch_sentinel1_sar(
        self,
        bbox: List[float],
        date_str: str,
        width: int = 512,
        height: int = 512,
    ) -> Tuple[Optional[np.ndarray], Optional[str], Optional[str]]:
        """
        Downloads [VV, VH] Sentinel-1 RTC C-band SAR COGs from Microsoft Planetary Computer Open Data
        (no credentials required) within +/- 6 days of target acquisition date (same year).
        """
        dt = str(date_str)[:10]
        try:
            dt_obj = datetime.strptime(dt, "%Y-%m-%d")
        except ValueError:
            return None, None, f"Invalid Sentinel-1 date '{date_str}'."

        with self._new_client() as client:
            features: List[Dict[str, Any]] = []
            for day_pad in (0, 2, 6):
                d_start = max(f"{dt[:4]}-01-01", (dt_obj - timedelta(days=day_pad)).strftime("%Y-%m-%d"))
                d_end = min(f"{dt[:4]}-12-31", (dt_obj + timedelta(days=day_pad)).strftime("%Y-%m-%d"))
                payload = {
                    "collections": ["sentinel-1-rtc"],
                    "bbox": [float(b) for b in bbox],
                    "datetime": f"{d_start}T00:00:00Z/{d_end}T23:59:59Z",
                    "limit": 6,
                }
                try:
                    raw = _request_with_retry(client, "POST", PLANETARY_COMPUTER_STAC_URL, json_body=payload)
                    features = json.loads(raw.decode("utf-8")).get("features", [])
                    if features:
                        break
                except Exception as err:
                    if day_pad == 6:
                        return None, None, f"Planetary Computer Sentinel-1 RTC STAC query failed: {err}"

            if not features:
                return None, None, f"No public Sentinel-1 RTC COG archived near {dt} (+/-6 days in {dt[:4]})."

            try:
                sas_raw = _request_with_retry(
                    client,
                    "GET",
                    "https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel-1-rtc",
                )
                sas_token = json.loads(sas_raw.decode("utf-8")).get("token", "")
            except Exception as err:
                return None, None, f"Planetary Computer Sentinel-1 SAS token failed: {err}"

            last_err = None
            for feat in features[:4]:
                assets = feat.get("assets", {})
                vv_url = assets.get("vv", {}).get("href")
                vh_url = assets.get("vh", {}).get("href")
                if not vv_url or not vh_url:
                    continue
                signed = [f"{u}{'&' if '?' in u else '?'}{sas_token}" if sas_token else u for u in (vv_url, vh_url)]
                try:
                    sar_bands = []
                    crs_detected = "EPSG:4326"
                    for u in signed:
                        arr2d, crs_str, err = _read_cog_band_window(
                            client, u, bbox, out_width=width, out_height=height, is_sar_float=True
                        )
                        if arr2d is None:
                            raise RuntimeError(err or "SAR COG window empty.")
                        if crs_str:
                            crs_detected = crs_str
                        sar_bands.append(arr2d)
                    return np.stack(sar_bands, axis=-1), f"planetary_computer_s1_rtc:{feat.get('id')}|{crs_detected}", None
                except Exception as err:
                    last_err = f"Sentinel-1 RTC COG read failed for {feat.get('id')}: {err}"

            return None, None, last_err or f"No valid Sentinel-1 RTC pixels over AOI near {dt}."


open_cog_client = OpenSentinel2COGClient()
