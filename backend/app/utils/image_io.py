import io
import math
import base64
from pathlib import Path
from typing import Tuple, Optional, Union, Dict, Any
import numpy as np
from PIL import Image, ImageDraw, ExifTags

from backend.app.config import settings

# Prevent decompression bomb DoS attacks
Image.MAX_IMAGE_PIXELS = settings.MAX_IMAGE_PIXELS


def _utm_to_latlon(easting: float, northing: float, zone: int, northern: bool = True) -> Tuple[float, float]:
    """Converts UTM Easting/Northing (meters) in WGS84 to geographic (lat, lon)."""
    a = 6378137.0
    e_sq = 0.00669437999014
    e_prime_sq = e_sq / (1.0 - e_sq)
    k0 = 0.9996

    x = easting - 500000.0
    y = northing if northern else northing - 10000000.0
    lon0 = math.radians((zone - 1) * 6 - 180 + 3)

    m = y / k0
    mu = m / (a * (1.0 - e_sq / 4.0 - 3.0 * e_sq ** 2 / 64.0 - 5.0 * e_sq ** 3 / 256.0))
    e1 = (1.0 - math.sqrt(1.0 - e_sq)) / (1.0 + math.sqrt(1.0 - e_sq))

    j1 = 3.0 * e1 / 2.0 - 27.0 * (e1 ** 3) / 32.0
    j2 = 21.0 * (e1 ** 2) / 16.0 - 55.0 * (e1 ** 4) / 32.0
    j3 = 151.0 * (e1 ** 3) / 96.0
    j4 = 1097.0 * (e1 ** 4) / 512.0

    fp = mu + j1 * math.sin(2.0 * mu) + j2 * math.sin(4.0 * mu) + j3 * math.sin(6.0 * mu) + j4 * math.sin(8.0 * mu)
    sin_fp = math.sin(fp)
    cos_fp = math.cos(fp)
    tan_fp = math.tan(fp)

    c1 = e_prime_sq * (cos_fp ** 2)
    t1 = tan_fp ** 2
    r1 = a * (1.0 - e_sq) / ((1.0 - e_sq * (sin_fp ** 2)) ** 1.5)
    n1 = a / math.sqrt(1.0 - e_sq * (sin_fp ** 2))
    d = x / (n1 * k0)

    q1 = n1 * tan_fp / r1
    q2 = (d ** 2) / 2.0
    q3 = (5.0 + 3.0 * t1 + 10.0 * c1 - 4.0 * (c1 ** 2) - 9.0 * e_prime_sq) * (d ** 4) / 24.0
    q4 = (61.0 + 90.0 * t1 + 298.0 * c1 + 45.0 * (t1 ** 2) - 3.0 * (c1 ** 2) - 252.0 * e_prime_sq) * (d ** 6) / 720.0
    lat = math.degrees(fp - q1 * (q2 - q3 + q4))

    q5 = d
    q6 = (1.0 + 2.0 * t1 + c1) * (d ** 3) / 6.0
    q7 = (5.0 - 2.0 * c1 + 28.0 * t1 - 3.0 * (c1 ** 2) + 8.0 * e_prime_sq + 24.0 * (t1 ** 2)) * (d ** 5) / 120.0
    lon = math.degrees(lon0 + (q5 - q6 + q7) / cos_fp)
    return round(lat, 6), round(lon, 6)


def _extract_geokeys_epsg(raw_keys: Any) -> Optional[int]:
    """Parses GeoTIFF GeoKeyDirectoryTag (34735) for GeographicTypeGeoKey (2048) or ProjectedCSTypeGeoKey (3072)."""
    try:
        vals = list(raw_keys)
        if len(vals) < 4:
            return None
        num_keys = int(vals[3])
        epsg = None
        for idx in range(num_keys):
            base = 4 + idx * 4
            if base + 3 >= len(vals):
                break
            key_id, tiff_tag_loc, count, val_offset = int(vals[base]), int(vals[base + 1]), int(vals[base + 2]), int(vals[base + 3])
            if tiff_tag_loc == 0 and count == 1:
                if key_id == 3072 and val_offset > 0:
                    return val_offset
                if key_id == 2048 and val_offset > 0:
                    epsg = val_offset
        return epsg
    except Exception:
        return None


def _convert_xy_to_wgs84(x: float, y: float, epsg: Optional[int]) -> Optional[Tuple[float, float]]:
    """Converts native raster coordinates (x, y) to (lat, lon) in WGS84 when CRS is known."""
    if epsg is None or epsg == 4326 or epsg == 4269:
        if -180.0 <= x <= 180.0 and -90.0 <= y <= 90.0:
            return round(float(y), 6), round(float(x), 6)
        return None
    if 32601 <= epsg <= 32660:
        return _utm_to_latlon(float(x), float(y), epsg - 32600, northern=True)
    if 32701 <= epsg <= 32760:
        return _utm_to_latlon(float(x), float(y), epsg - 32700, northern=False)
    if epsg == 3857:
        lon = math.degrees(float(x) / 6378137.0)
        lat = math.degrees(2.0 * math.atan(math.exp(float(y) / 6378137.0)) - math.pi / 2.0)
        if -180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0:
            return round(lat, 6), round(lon, 6)
    return None


def _extract_exif_gps(file_bytes: bytes) -> Optional[Tuple[float, float]]:
    """Extracts decimal WGS84 (lat, lon) from image EXIF GPS tags when available."""
    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            exif = img.getexif()
            if not exif:
                return None
            gps_info = None
            for tag_id, val in exif.items():
                if ExifTags.TAGS.get(tag_id) == "GPSInfo":
                    gps_info = val
                    break
            if not gps_info and hasattr(exif, "get_ifd"):
                try:
                    gps_info = exif.get_ifd(0x8825)
                except Exception:
                    gps_info = None
            if not gps_info or not isinstance(gps_info, dict):
                return None

            parsed = {ExifTags.GPSTAGS.get(k, k): v for k, v in gps_info.items()}
            lat_dms = parsed.get("GPSLatitude")
            lon_dms = parsed.get("GPSLongitude")
            if not lat_dms or not lon_dms or len(lat_dms) < 3 or len(lon_dms) < 3:
                return None

            def to_deg(dms) -> float:
                return float(dms[0]) + float(dms[1]) / 60.0 + float(dms[2]) / 3600.0

            lat = to_deg(lat_dms)
            lon = to_deg(lon_dms)
            if str(parsed.get("GPSLatitudeRef", "N")).upper().startswith("S"):
                lat = -lat
            if str(parsed.get("GPSLongitudeRef", "E")).upper().startswith("W"):
                lon = -lon
            if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0 and not (lat == 0.0 and lon == 0.0):
                return round(lat, 6), round(lon, 6)
    except Exception:
        return None
    return None


def extract_raster_metadata(file_bytes: bytes, filename: str = "") -> Dict[str, Any]:
    """
    Inspects GeoTIFF tags (33550, 33922, 34264, 34735) and EXIF GPS metadata
    to extract verified coordinates, CRS, bounding box, and resolution without guessing from filenames.
    """
    meta: Dict[str, Any] = {
        "is_georeferenced": False,
        "location_available": False,
        "crs": None,
        "epsg": None,
        "transform": None,
        "resolution_m": None,
        "bbox": None,          # [min_lat, min_lon, max_lat, max_lon]
        "center": None,        # {"lat": float, "lon": float}
        "location_label": "Location metadata unavailable",
        "metadata_source": "none",
    }
    is_tiff = filename.lower().endswith((".tif", ".tiff")) or file_bytes[:4] in (b"II*\x00", b"MM\x00*")
    if is_tiff:
        try:
            import tifffile
            with tifffile.TiffFile(io.BytesIO(file_bytes)) as tif:
                page = tif.pages[0]
                tags = page.tags
                has_geo_tags = any(code in tags for code in (33550, 33922, 34264, 34735))
                if has_geo_tags:
                    meta["is_georeferenced"] = True
                    meta["metadata_source"] = "GeoTIFF"
                    epsg = _extract_geokeys_epsg(tags[34735].value) if 34735 in tags else None
                    if epsg is None:
                        epsg = 4326
                    meta["epsg"] = epsg
                    meta["crs"] = f"EPSG:{epsg}"

                    h = int(page.imagelength or 0)
                    w = int(page.imagewidth or 0)
                    # Handle planar/multi-page 2-band TIFFs where page.imagewidth reports channel count
                    try:
                        if tif.series and len(tif.series[0].shape) >= 2:
                            s_shape = tif.series[0].shape
                            if len(s_shape) == 3 and s_shape[2] in (1, 2, 3, 4, 8, 12) and s_shape[1] > 16:
                                h, w = int(s_shape[0]), int(s_shape[1])
                            elif len(s_shape) == 3 and s_shape[0] in (1, 2, 3, 4, 8, 12) and s_shape[2] > 16:
                                h, w = int(s_shape[1]), int(s_shape[2])
                    except Exception:
                        pass
                    origin_x, origin_y = None, None
                    scale_x, scale_y = None, None

                    if 34264 in tags:
                        mat = list(tags[34264].value)
                        if len(mat) >= 8:
                            scale_x = float(mat[0])
                            scale_y = abs(float(mat[5]))
                            origin_x = float(mat[3])
                            origin_y = float(mat[7])
                            meta["transform"] = (float(mat[0]), float(mat[1]), float(mat[3]), float(mat[4]), float(mat[5]), float(mat[7]))

                    if 33550 in tags:
                        scale = list(tags[33550].value)
                        if len(scale) >= 2:
                            scale_x = float(scale[0])
                            scale_y = float(scale[1])
                            meta["transform"] = (scale_x, 0.0, origin_x or 0.0, 0.0, -scale_y, origin_y or 0.0)

                    if 33922 in tags:
                        tp = list(tags[33922].value)
                        if len(tp) >= 6:
                            i_px, j_px, _, gx, gy, _ = [float(v) for v in tp[:6]]
                            if scale_x is not None and scale_y is not None:
                                origin_x = gx - i_px * scale_x
                                origin_y = gy + j_px * scale_y
                            else:
                                origin_x, origin_y = gx, gy
                            if meta["transform"] is None:
                                sx = scale_x or 0.0001
                                sy = scale_y or 0.0001
                                meta["transform"] = (sx, 0.0, origin_x, 0.0, -sy, origin_y)

                    if scale_x is not None and scale_x > 0:
                        if epsg == 4326 and scale_x < 0.1:
                            meta["resolution_m"] = round(scale_x * 111320.0, 2)
                        elif 0.1 <= scale_x <= 1000.0:
                            meta["resolution_m"] = round(scale_x, 2)

                    if origin_x is not None and origin_y is not None:
                        sx = scale_x or (0.0001 if epsg == 4326 else 10.0)
                        sy = scale_y or sx
                        x_end = origin_x + max(1, w) * sx
                        y_end = origin_y - max(1, h) * sy
                        p_ul = _convert_xy_to_wgs84(origin_x, origin_y, epsg)
                        p_lr = _convert_xy_to_wgs84(x_end, y_end, epsg)
                        if p_ul and p_lr:
                            min_lat = min(p_ul[0], p_lr[0])
                            max_lat = max(p_ul[0], p_lr[0])
                            min_lon = min(p_ul[1], p_lr[1])
                            max_lon = max(p_ul[1], p_lr[1])
                            c_lat = round((min_lat + max_lat) / 2.0, 5)
                            c_lon = round((min_lon + max_lon) / 2.0, 5)
                            meta["bbox"] = [round(min_lat, 5), round(min_lon, 5), round(max_lat, 5), round(max_lon, 5)]
                            meta["center"] = {"lat": c_lat, "lon": c_lon}
                            meta["location_available"] = True
                            meta["location_label"] = f"{abs(c_lat):.4f}° {'N' if c_lat >= 0 else 'S'}, {abs(c_lon):.4f}° {'E' if c_lon >= 0 else 'W'} ({meta['crs']})"
                            return meta
        except Exception:
            pass

    # Fallback: check EXIF GPS for JPEG, PNG, WEBP, or non-GeoTIFF images
    gps = _extract_exif_gps(file_bytes)
    if gps:
        c_lat, c_lon = gps
        pad = 0.01
        meta["is_georeferenced"] = False
        meta["location_available"] = True
        meta["crs"] = "EPSG:4326"
        meta["epsg"] = 4326
        meta["center"] = {"lat": c_lat, "lon": c_lon}
        meta["bbox"] = [round(c_lat - pad, 5), round(c_lon - pad, 5), round(c_lat + pad, 5), round(c_lon + pad, 5)]
        meta["metadata_source"] = "EXIF GPS"
        meta["location_label"] = f"{abs(c_lat):.4f}° {'N' if c_lat >= 0 else 'S'}, {abs(c_lon):.4f}° {'E' if c_lon >= 0 else 'W'} (EXIF GPS)"
    return meta


def check_spatial_compatibility(
    meta1: Dict[str, Any],
    meta2: Dict[str, Any],
    shape1: Optional[Tuple[int, ...]] = None,
    shape2: Optional[Tuple[int, ...]] = None
) -> Dict[str, Any]:
    """
    Validates spatial compatibility between two bi-temporal images (CRS, resolution, dimensions, and bbox overlap).
    """
    warnings = []
    if meta1.get("crs") and meta2.get("crs") and meta1["crs"] != meta2["crs"]:
        return {
            "compatible": False,
            "reason": f"Incompatible coordinate reference systems: T1 is {meta1['crs']} while T2 is {meta2['crs']}.",
            "overlap_pct": 0.0,
        }

    r1, r2 = meta1.get("resolution_m"), meta2.get("resolution_m")
    if r1 and r2 and max(r1, r2) / max(0.01, min(r1, r2)) > 2.0:
        return {
            "compatible": False,
            "reason": f"Incompatible spatial resolutions: T1 is {r1}m GSD while T2 is {r2}m GSD.",
            "overlap_pct": 0.0,
        }

    bb1, bb2 = meta1.get("bbox"), meta2.get("bbox")
    overlap_pct = 100.0
    if bb1 and bb2 and len(bb1) == 4 and len(bb2) == 4:
        inter_min_lat = max(bb1[0], bb2[0])
        inter_min_lon = max(bb1[1], bb2[1])
        inter_max_lat = min(bb1[2], bb2[2])
        inter_max_lon = min(bb1[3], bb2[3])
        if inter_min_lat >= inter_max_lat or inter_min_lon >= inter_max_lon:
            return {
                "compatible": False,
                "reason": (
                    f"Incompatible spatial coverage: T1 bbox {[round(x, 3) for x in bb1]} and "
                    f"T2 bbox {[round(x, 3) for x in bb2]} do not overlap."
                ),
                "overlap_pct": 0.0,
            }
        area1 = max(1e-9, (bb1[2] - bb1[0]) * (bb1[3] - bb1[1]))
        inter_area = (inter_max_lat - inter_min_lat) * (inter_max_lon - inter_min_lon)
        overlap_pct = round(min(100.0, (inter_area / area1) * 100.0), 1)
        if overlap_pct < 25.0:
            return {
                "compatible": False,
                "reason": f"Insufficient spatial overlap between T1 and T2 ({overlap_pct}% overlap; >= 25% required).",
                "overlap_pct": overlap_pct,
            }

    if shape1 and shape2:
        h1, w1 = shape1[:2]
        h2, w2 = shape2[:2]
        if max(h1 / max(1, h2), h2 / max(1, h1)) > 4.0 or max(w1 / max(1, w2), w2 / max(1, w1)) > 4.0:
            warnings.append(f"T1 ({w1}x{h1}) and T2 ({w2}x{h2}) dimensions differ noticeably; resampled for comparison.")

    return {
        "compatible": True,
        "reason": "Spatially compatible",
        "overlap_pct": overlap_pct,
        "warnings": warnings,
    }


def load_image_from_bytes(
    file_bytes: bytes,
    filename: str = "",
    preserve_multiband: bool = False
) -> Tuple[np.ndarray, str]:
    """
    Loads an image from raw bytes into a numpy array.
    When preserve_multiband=True and the input is a multi-band/16-bit TIFF, preserves raw bands and dtype
    so downstream scientific index computation (e.g., B08 NIR for NDVI/NDWI) does not degrade to RGB proxies.
    Returns (image_array, format_str).
    Supports GeoTIFF / TIFF (including 16-bit multispectral / float / 2D single-band), PNG, JPEG, WEBP.
    """
    if not file_bytes:
        raise ValueError("Empty image byte stream.")

    try:
        # Check if TIFF and try tifffile first if available
        is_tiff = filename.lower().endswith((".tif", ".tiff")) or file_bytes[:4] in (b"II*\x00", b"MM\x00*")
        if is_tiff:
            try:
                import tifffile
                arr = tifffile.imread(io.BytesIO(file_bytes))
                is_sar_img = any(k in filename.lower() for k in ["sar", "s1", "risat"])
                if arr.ndim >= 3 and arr.shape[0] in (1, 2, 3, 4, 8, 12) and arr.shape[0] < arr.shape[1]:
                    # Channel-first format (C, H, W) -> (H, W, C)
                    arr = np.transpose(arr, (1, 2, 0))
                if preserve_multiband:
                    return arr, "TIFF"
                if arr.ndim == 2:
                    if arr.dtype != np.uint8 or is_sar_img:
                        arr = normalize_remote_sensing_bands(arr, is_sar=is_sar_img)
                    else:
                        arr = np.repeat(arr[:, :, np.newaxis], 3, axis=2)
                elif arr.ndim >= 3:
                    if arr.dtype != np.uint8 or is_sar_img:
                        arr = normalize_remote_sensing_bands(arr, is_sar=is_sar_img)
                    elif arr.shape[2] == 1:
                        arr = np.repeat(arr, 3, axis=2)
                    elif arr.shape[2] == 2:
                        arr = np.stack([arr[:, :, 0], arr[:, :, 1], arr[:, :, 0]], axis=2)
                return arr, "TIFF"
            except Exception:
                pass  # Fall back to PIL

        pil_img = Image.open(io.BytesIO(file_bytes))
        fmt = pil_img.format or "PNG"

        # Convert to RGB if needed
        if pil_img.mode in ("RGBA", "LA"):
            background = Image.new("RGB", pil_img.size, (255, 255, 255))
            background.paste(pil_img, mask=pil_img.split()[-1])
            pil_img = background
        elif pil_img.mode in ("I;16", "I", "F"):
            raw_arr = np.array(pil_img, dtype=np.float32)
            arr = normalize_remote_sensing_bands(raw_arr)
            return arr, fmt
        elif pil_img.mode != "RGB":
            pil_img = pil_img.convert("RGB")

        arr = np.array(pil_img, dtype=np.uint8)
        return arr, fmt
    except Exception as e:
        raise ValueError(f"Failed to decode image bytes: {str(e)}")


def extract_optical_sar_from_package(file_bytes: bytes, filename: str = "") -> Tuple[np.ndarray, np.ndarray]:
    """
    Extracts co-registered (optical_rgb, sar_rgb) arrays from a single multi-band TIFF (>= 4 bands).
    Raises ValueError cleanly if the uploaded file is only an ordinary RGB/grayscale image without SAR bands.
    """
    is_tiff = filename.lower().endswith((".tif", ".tiff")) or file_bytes[:4] in (b"II*\x00", b"MM\x00*")
    if not is_tiff:
        raise ValueError(
            "Single-file Optical + SAR mode requires a co-registered multi-band GeoTIFF/TIFF "
            "(>= 4 channels combining Optical RGB + SAR bands). Ordinary PNG/JPEG/WEBP images do not contain SAR data."
        )
    try:
        import tifffile
        raw = tifffile.imread(io.BytesIO(file_bytes))
    except Exception as exc:
        raise ValueError(f"Unable to read multi-band TIFF package: {exc}")

    if raw.ndim == 2:
        raise ValueError("Uploaded TIFF only contains 1 channel; both Optical RGB and SAR channels are required.")
    if raw.shape[0] in (1, 2, 3, 4, 5, 6, 8, 12) and raw.shape[0] < raw.shape[1]:
        raw = np.transpose(raw, (1, 2, 0))
    if raw.shape[2] < 4:
        raise ValueError(
            f"Uploaded TIFF has {raw.shape[2]} channel(s). Optical + SAR fusion requires >= 4 channels "
            "(channels 1-3 Optical RGB + channel 4+ SAR backscatter)."
        )

    opt_raw = raw[:, :, :3]
    sar_raw = raw[:, :, 3:]
    opt_rgb = opt_raw.astype(np.uint8) if opt_raw.dtype == np.uint8 else normalize_remote_sensing_bands(opt_raw, is_sar=False)
    sar_rgb = sar_raw if (sar_raw.dtype == np.uint8 and sar_raw.shape[2] >= 3) else normalize_remote_sensing_bands(sar_raw, is_sar=True)
    if sar_rgb.ndim == 2:
        sar_rgb = np.repeat(sar_rgb[:, :, np.newaxis], 3, axis=2)
    elif sar_rgb.shape[2] == 1:
        sar_rgb = np.repeat(sar_rgb, 3, axis=2)
    elif sar_rgb.shape[2] == 2:
        sar_rgb = np.stack([sar_rgb[:, :, 0], sar_rgb[:, :, 1], sar_rgb[:, :, 0]], axis=2)
    else:
        sar_rgb = sar_rgb[:, :, :3]
    return opt_rgb, sar_rgb


def load_image_from_path(file_path: Union[str, Path], preserve_multiband: bool = False) -> Tuple[np.ndarray, str]:
    """
    Loads an image from a filesystem path into a numpy array.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Satellite image file not found: {path}")
    with open(path, "rb") as f:
        content = f.read()
    return load_image_from_bytes(content, filename=path.name, preserve_multiband=preserve_multiband)


def normalize_remote_sensing_bands(arr: np.ndarray, is_sar: bool = False) -> np.ndarray:
    """
    Normalizes remote sensing bands using robust percentile stretching (2% to 98%).
    If SAR, converts amplitude to decibels first.
    """
    arr_float = arr.astype(np.float32)

    if is_sar:
        # Convert SAR amplitude to dB scale
        arr_float = np.clip(arr_float, 1e-5, None)
        arr_float = 10.0 * np.log10(arr_float ** 2)

    if arr.ndim == 2:
        channels = [arr_float]
    else:
        channels = [arr_float[:, :, c] for c in range(arr_float.shape[2])]

    out_channels = []
    for ch in channels:
        p2, p98 = np.percentile(ch, (2, 98))
        if p98 > p2:
            stretched = np.clip((ch - p2) / (p98 - p2) * 255.0, 0, 255)
        else:
            stretched = np.zeros_like(ch)
        out_channels.append(stretched.astype(np.uint8))

    if len(out_channels) == 1:
        return np.repeat(out_channels[0][:, :, np.newaxis], 3, axis=2)
    elif len(out_channels) >= 3:
        return np.stack(out_channels[:3], axis=2)
    else:
        return np.stack([out_channels[0], out_channels[1], out_channels[0]], axis=2)


def numpy_to_base64(arr: np.ndarray, format: str = "PNG") -> str:
    """Encodes a uint8 numpy image array to a base64 data URI string."""
    if arr.dtype != np.uint8:
        arr = np.clip(arr, 0, 255).astype(np.uint8)
    pil_img = Image.fromarray(arr)
    buffer = io.BytesIO()
    pil_img.save(buffer, format=format)
    b64_str = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/{format.lower()};base64,{b64_str}"


def create_color_mask_overlay(
    base_image: np.ndarray,
    mask: np.ndarray,
    color_rgb: Tuple[int, int, int] = (255, 0, 0),
    alpha: float = 0.5
) -> np.ndarray:
    """
    Blends a binary/intensity mask (0 to 1 or 0 to 255) as a semi-transparent color overlay
    on top of the base image.
    """
    if base_image.ndim == 2:
        base_image = np.repeat(base_image[:, :, np.newaxis], 3, axis=2)
    elif base_image.shape[2] > 3:
        base_image = base_image[:, :, :3]

    h, w = base_image.shape[:2]
    if mask.ndim == 3:
        mask = mask.mean(axis=2)
    if mask.max() > 1.0:
        mask = mask.astype(np.float32) / 255.0

    if mask.shape[:2] != (h, w):
        pil_mask = Image.fromarray((mask * 255).astype(np.uint8)).resize((w, h), Image.NEAREST)
        mask = np.array(pil_mask, dtype=np.float32) / 255.0

    colored_layer = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        colored_layer[:, :, c] = color_rgb[c]

    base_float = base_image.astype(np.float32)
    mask_weight = (mask[:, :, np.newaxis] * alpha)
    blended = base_float * (1.0 - mask_weight) + colored_layer * mask_weight
    return np.clip(blended, 0, 255).astype(np.uint8)


def draw_boxes_on_image(
    image: np.ndarray,
    boxes: list,
    color_rgb: Tuple[int, int, int] = (0, 255, 128),
    thickness: int = 3
) -> np.ndarray:
    """Draws bounding boxes and labels onto an image array."""
    pil_img = Image.fromarray(image.copy())
    draw = ImageDraw.Draw(pil_img)

    for box in boxes:
        xmin = getattr(box, 'xmin', box.get('xmin', 0))
        ymin = getattr(box, 'ymin', box.get('ymin', 0))
        xmax = getattr(box, 'xmax', box.get('xmax', 0))
        ymax = getattr(box, 'ymax', box.get('ymax', 0))
        label = getattr(box, 'label', box.get('label', 'Detection'))
        score = getattr(box, 'score', box.get('score', 1.0))

        for i in range(thickness):
            draw.rectangle([xmin - i, ymin - i, xmax + i, ymax + i], outline=color_rgb)

        text = f"{label} ({score:.0%})"
        draw.rectangle([xmin, max(0, ymin - 20), xmin + len(text) * 8 + 8, ymin], fill=color_rgb)
        draw.text((xmin + 4, max(0, ymin - 18)), text, fill=(0, 0, 0))

    return np.array(pil_img)
