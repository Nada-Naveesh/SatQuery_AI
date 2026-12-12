"""
SatQuery AI - Geospatial Spatial Alignment & Co-Registration
Ensures pixel-grid alignment, CRS consistency, and spatial overlap between multi-temporal scenes.
"""

from typing import Optional, Tuple
from dataclasses import dataclass
import numpy as np
from PIL import Image

from backend.app.processing.raster_loader import RasterScene


@dataclass
class AlignmentResult:
    """Output of the spatial alignment pipeline."""
    scene1: RasterScene
    scene2: RasterScene
    registration_quality: str  # 'good', 'fair', 'poor'
    overlap_percentage: float
    aligned_height: int
    aligned_width: int
    dx_px: float = 0.0
    dy_px: float = 0.0
    shift_magnitude_px: float = 0.0
    phase_correlation_peak: float = 1.0
    shift_corrected: bool = False
    warning: Optional[str] = None


def estimate_registration_shift(arr1: np.ndarray, arr2: np.ndarray) -> Tuple[float, float, float]:
    """
    Estimates translational spatial shift (dx, dy) in pixels between two images
    using 2D FFT Phase Correlation over normalized luminance gradients.
    Returns (dx_px, dy_px, peak_response).
    """
    if arr1.shape[:2] != arr2.shape[:2]:
        return 0.0, 0.0, 0.0
    h, w = arr1.shape[:2]
    if h < 16 or w < 16:
        return 0.0, 0.0, 0.0

    g1 = arr1[:, :, :3].mean(axis=2).astype(np.float32) if arr1.ndim == 3 else arr1.astype(np.float32)
    g2 = arr2[:, :, :3].mean(axis=2).astype(np.float32) if arr2.ndim == 3 else arr2.astype(np.float32)

    g1 = g1 - float(np.mean(g1))
    g2 = g2 - float(np.mean(g2))
    if float(np.std(g1)) < 1e-6 or float(np.std(g2)) < 1e-6:
        return 0.0, 0.0, 0.0

    win_y = np.hanning(h)[:, np.newaxis]
    win_x = np.hanning(w)[np.newaxis, :]
    window = win_y * win_x

    f1 = np.fft.fft2(g1 * window)
    f2 = np.fft.fft2(g2 * window)
    cross_power = f1 * np.conj(f2)
    denom = np.abs(cross_power)
    denom = np.where(denom < 1e-8, 1e-8, denom)
    r = np.fft.ifft2(cross_power / denom)
    r_abs = np.abs(r)

    max_idx = np.unravel_index(np.argmax(r_abs), r_abs.shape)
    peak = float(r_abs[max_idx])
    dy, dx = int(max_idx[0]), int(max_idx[1])

    if dy > h // 2:
        dy -= h
    if dx > w // 2:
        dx -= w

    return float(dx), float(dy), round(peak, 4)


def align_scenes(
    scene1: RasterScene,
    scene2: RasterScene,
    target_dim: Optional[Tuple[int, int]] = None
) -> AlignmentResult:
    """
    Co-registers two multi-temporal scenes into an identical pixel analysis grid,
    estimates translational shift via 2D FFT Phase Correlation, and warns on misregistration.
    """
    h1, w1 = scene1.height, scene1.width
    h2, w2 = scene2.height, scene2.width

    target_h, target_w = target_dim or (h2, w2)
    warning = None
    quality = "good"
    overlap_pct = 100.0

    # Bounding box overlap estimation if available
    if scene1.bbox and scene2.bbox:
        b1 = scene1.bbox
        b2 = scene2.bbox
        # Format: [min_lat, min_lon, max_lat, max_lon]
        inter_min_lat = max(b1[0], b2[0])
        inter_min_lon = max(b1[1], b2[1])
        inter_max_lat = min(b1[2], b2[2])
        inter_max_lon = min(b1[3], b2[3])

        if inter_min_lat >= inter_max_lat or inter_min_lon >= inter_max_lon:
            overlap_pct = 0.0
            quality = "poor"
            warning = "These scenes cover different geographic areas. The comparison may be unreliable."
        else:
            area1 = (b1[2] - b1[0]) * (b1[3] - b1[1])
            inter_area = (inter_max_lat - inter_min_lat) * (inter_max_lon - inter_min_lon)
            overlap_pct = min(100.0, max(0.0, (inter_area / max(area1, 1e-6)) * 100.0))
            if overlap_pct < 60.0:
                quality = "fair"
                warning = f"Scene overlap is limited ({overlap_pct:.1f}%). Edge artifacts may appear."

    # Resample scene 1 if needed (using float32 Image mode 'F' so 16-bit NIR/reflectance precision is preserved)
    if (h1, w1) != (target_h, target_w):
        quality = "fair" if quality == "good" else quality
        resampled_data = np.zeros((target_h, target_w, scene1.num_channels), dtype=np.float32)
        for c in range(scene1.num_channels):
            band_img = Image.fromarray(scene1.data[:, :, c].astype(np.float32), mode="F")
            resampled_band = band_img.resize((target_w, target_h), Image.BILINEAR)
            resampled_data[:, :, c] = np.array(resampled_band, dtype=np.float32)

        tc_img = Image.fromarray(scene1.true_color).resize((target_w, target_h), Image.BILINEAR)
        resampled_tc = np.array(tc_img, dtype=np.uint8)

        s1_aligned = RasterScene(
            data=resampled_data,
            channels=scene1.channels,
            height=target_h,
            width=target_w,
            num_channels=scene1.num_channels,
            resolution_m=scene2.resolution_m,
            crs=scene2.crs,
            bbox=scene1.bbox,
            true_color=resampled_tc
        )
    else:
        s1_aligned = scene1

    # Resample scene 2 if needed (e.g. when target_dim specified)
    if (h2, w2) != (target_h, target_w):
        resampled_data2 = np.zeros((target_h, target_w, scene2.num_channels), dtype=np.float32)
        for c in range(scene2.num_channels):
            band_img2 = Image.fromarray(scene2.data[:, :, c].astype(np.float32), mode="F")
            resampled_band2 = band_img2.resize((target_w, target_h), Image.BILINEAR)
            resampled_data2[:, :, c] = np.array(resampled_band2, dtype=np.float32)

        tc_img2 = Image.fromarray(scene2.true_color).resize((target_w, target_h), Image.BILINEAR)
        resampled_tc2 = np.array(tc_img2, dtype=np.uint8)

        s2_aligned = RasterScene(
            data=resampled_data2,
            channels=scene2.channels,
            height=target_h,
            width=target_w,
            num_channels=scene2.num_channels,
            resolution_m=scene2.resolution_m,
            crs=scene2.crs,
            bbox=scene2.bbox,
            true_color=resampled_tc2
        )
    else:
        s2_aligned = scene2

    # Estimate sub-pixel / pixel shift between co-registered grids via 2D FFT Phase Correlation
    dx_px, dy_px, peak = estimate_registration_shift(s1_aligned.true_color, s2_aligned.true_color)
    shift_mag = round(float(np.hypot(dx_px, dy_px)), 2)

    # Apply deterministic integer-pixel roll correction if shift >= 1.5 px with confident correlation peak
    shift_corrected = False
    if 1.5 <= shift_mag <= 24.0 and peak >= 0.08:
        ix, iy = int(round(-dx_px)), int(round(-dy_px))
        if ix != 0 or iy != 0:
            shifted_data = np.roll(s1_aligned.data, shift=(iy, ix), axis=(0, 1))
            shifted_tc = np.roll(s1_aligned.true_color, shift=(iy, ix), axis=(0, 1))
            s1_aligned = RasterScene(
                data=shifted_data,
                channels=s1_aligned.channels,
                height=s1_aligned.height,
                width=s1_aligned.width,
                num_channels=s1_aligned.num_channels,
                resolution_m=s1_aligned.resolution_m,
                crs=s1_aligned.crs,
                bbox=s1_aligned.bbox,
                true_color=shifted_tc,
            )
            shift_corrected = True
    elif shift_mag > 4.0 and peak >= 0.08:
        quality = "poor"
        warning = (
            (warning + " " if warning else "")
            + f"Large registration offset detected (dx={dx_px:.1f}px, dy={dy_px:.1f}px); boundary artifacts likely."
        )

    return AlignmentResult(
        scene1=s1_aligned,
        scene2=s2_aligned,
        registration_quality=quality,
        overlap_percentage=round(overlap_pct, 1),
        aligned_height=target_h,
        aligned_width=target_w,
        dx_px=round(dx_px, 2),
        dy_px=round(dy_px, 2),
        shift_magnitude_px=shift_mag,
        phase_correlation_peak=peak,
        shift_corrected=shift_corrected,
        warning=warning
    )
