import io
import base64
from pathlib import Path
from typing import Tuple, Optional, Union, Dict, Any
import numpy as np
from PIL import Image, ImageDraw

from backend.app.config import settings

# Prevent decompression bomb DoS attacks
Image.MAX_IMAGE_PIXELS = settings.MAX_IMAGE_PIXELS


def extract_raster_metadata(file_bytes: bytes, filename: str = "") -> Dict[str, Any]:
    """
    Inspects GeoTIFF / TIFF tags for embedded CRS or affine georeferencing metadata.
    Returns dict with 'is_georeferenced', 'crs', 'transform', and 'resolution_m'.
    """
    meta: Dict[str, Any] = {
        "is_georeferenced": False,
        "crs": None,
        "transform": None,
        "resolution_m": None,
    }
    is_tiff = filename.lower().endswith((".tif", ".tiff")) or file_bytes[:4] in (b"II*\x00", b"MM\x00*")
    if not is_tiff:
        return meta

    try:
        import tifffile
        with tifffile.TiffFile(io.BytesIO(file_bytes)) as tif:
            page = tif.pages[0]
            # Check GeoTIFF tags: ModelPixelScaleTag (33550), ModelTiepointTag (33922), ModelTransformationTag (34264), GeoKeyDirectoryTag (34735)
            tags = page.tags
            has_geo_tags = any(code in tags for code in (33550, 33922, 34264, 34735))
            if has_geo_tags:
                meta["is_georeferenced"] = True
                meta["crs"] = "EPSG:4326"
                if 33550 in tags:
                    scale = tags[33550].value
                    if scale and len(scale) >= 2:
                        meta["transform"] = (float(scale[0]), 0.0, 0.0, 0.0, -float(scale[1]), 0.0)
                        if 1.0 <= float(scale[0]) <= 1000.0:
                            meta["resolution_m"] = float(scale[0])
    except Exception:
        pass
    return meta


def load_image_from_bytes(file_bytes: bytes, filename: str = "") -> Tuple[np.ndarray, str]:
    """
    Loads an image from raw bytes into an RGB numpy uint8 array.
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
                if arr.ndim == 2:
                    if arr.dtype != np.uint8 or is_sar_img:
                        arr = normalize_remote_sensing_bands(arr, is_sar=is_sar_img)
                    else:
                        arr = np.repeat(arr[:, :, np.newaxis], 3, axis=2)
                elif arr.ndim >= 3:
                    if arr.shape[0] in (1, 2, 3, 4, 8, 12) and arr.shape[0] < arr.shape[1]:
                        # Channel-first format (C, H, W) -> (H, W, C)
                        arr = np.transpose(arr, (1, 2, 0))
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


def load_image_from_path(file_path: Union[str, Path]) -> Tuple[np.ndarray, str]:
    """
    Loads an image from a filesystem path into an RGB numpy uint8 array.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Satellite image file not found: {path}")
    with open(path, "rb") as f:
        content = f.read()
    return load_image_from_bytes(content, filename=path.name)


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
