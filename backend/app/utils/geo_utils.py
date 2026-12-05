from typing import Dict, Any
import numpy as np


def ensure_rgb_array(img: np.ndarray) -> np.ndarray:
    """Normalizes 2D, 1-ch, 2-ch, or >3-ch arrays safely into (H, W, 3) float32/uint8 view."""
    if img.ndim == 2:
        return np.repeat(img[:, :, np.newaxis], 3, axis=2)
    if img.ndim == 3:
        if img.shape[2] == 1:
            return np.repeat(img, 3, axis=2)
        if img.shape[2] == 2:
            return np.stack([img[:, :, 0], img[:, :, 1], img[:, :, 0]], axis=2)
        if img.shape[2] > 3:
            return img[:, :, :3]
    return img


def estimate_spatial_metrics(mask: np.ndarray, gsd_meters: float = 10.0) -> Dict[str, Any]:
    """
    Calculates real-world spatial area metrics from a binary mask given Ground Sampling Distance.
    Default GSD is 10.0m (Sentinel-2 visual bands).
    """
    if mask.max() > 1.0:
        binary_mask = (mask > 127).astype(np.uint8)
    else:
        binary_mask = (mask > 0.5).astype(np.uint8)

    pixel_count = int(np.sum(binary_mask))
    total_pixels = binary_mask.size

    pixel_area_m2 = gsd_meters * gsd_meters
    total_area_m2 = pixel_count * pixel_area_m2
    hectares = total_area_m2 / 10000.0
    percentage = (pixel_count / total_pixels) * 100.0 if total_pixels > 0 else 0.0

    return {
        "pixel_count": pixel_count,
        "total_pixels": total_pixels,
        "coverage_percentage": round(percentage, 2),
        "area_m2": round(total_area_m2, 2),
        "area_hectares": round(hectares, 2),
        "gsd_meters": gsd_meters
    }


def detect_modality_heuristics(filename: str, channels: int, arr: np.ndarray) -> str:
    """
    Detects whether an image is optical, multispectral, or SAR based on filename tags and channel statistics.
    """
    fn_lower = filename.lower()
    if any(k in fn_lower for k in ["sar", "s1", "risat", "vv", "vh", "radar"]):
        return "sar"
    if any(k in fn_lower for k in ["cartosat", "s2", "sentinel2", "optical", "rgb", "landsat"]):
        return "optical"
    if channels > 4:
        return "multispectral"

    if arr.ndim == 2 or (arr.ndim == 3 and arr.shape[2] >= 2 and np.allclose(arr[:, :, 0], arr[:, :, 1])):
        return "sar"

    return "optical"
