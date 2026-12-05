import time
from typing import Dict, Any, List, Optional
import numpy as np

from backend.app.tools.base_tool import BaseSpecialistTool, ToolResult
from backend.app.utils.image_io import (
    numpy_to_base64,
    create_color_mask_overlay
)
from backend.app.utils.geo_utils import estimate_spatial_metrics, ensure_rgb_array


class RSVqaTool(BaseSpecialistTool):
    """
    Remote Sensing Visual Question Answering (RS-VQA) Specialist.
    Combines multispectral reflectance heuristics with the PyTorch BigEarthNet
    MultimodalRSAdapter land-cover classifier for single-scene VQA.
    """
    @property
    def name(self) -> str:
        return "remote_sensing_vqa_tool"

    @property
    def task_type(self) -> str:
        return "visual_question_answering"

    @property
    def model_checkpoint(self) -> str:
        return "bigearthnet-cnn-adapter-v1+spectral"

    def run(
        self,
        images: List[np.ndarray],
        query: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None
    ) -> ToolResult:
        start_t = time.perf_counter()
        params = parameters or {}
        gsd_m = float(params.get("resolution_m") or 10.0)
        is_georef = bool(params.get("is_georeferenced", True))

        img = ensure_rgb_array(images[0])
        q = (query or "").lower().strip()

        r = img[:, :, 0].astype(np.float32) / 255.0
        g = img[:, :, 1].astype(np.float32) / 255.0
        b = img[:, :, 2].astype(np.float32) / 255.0
        brightness = (r + g + b) / 3.0

        # Spectral indices (consistent with processing/indices.py RGB proxy)
        ndvi_proxy = np.clip((g - r) / (g + r + 1e-5), -1.0, 1.0)
        is_water_cand = (brightness < 0.45) & (b > r * 0.90) & (g < b * 1.35)
        ndwi_proxy = np.where(is_water_cand, (b - r) / (b + r + 1e-5), -0.3)

        water_mask = (ndwi_proxy > 0.03) & (brightness < 0.62)
        veg_mask = (ndvi_proxy > 0.08) & (~water_mask) & (brightness < 0.78)
        urban_mask = (brightness > 0.60) & (~water_mask) & (~veg_mask)

        # Neural domain adaptation prediction via BigEarthNet adapter
        adapter_res: Dict[str, Any] = {}
        try:
            from backend.app.models.adaptation.adapter import get_adapted_model
            adapter = get_adapted_model()
            adapter_res = adapter.predict_land_cover(img)
        except Exception:
            adapter_res = {}

        top_classes = adapter_res.get("top_classes", [])
        top_class_str = (
            ", ".join(f"{c['class_name']} ({c['probability']:.0%})" for c in top_classes[:2])
            if top_classes else None
        )

        # Dynamic quality-based confidence from spectral separation
        spectral_contrast = float(np.clip(np.std(brightness) * 3.0 + 0.45, 0.55, 0.96))
        mean_ndvi = float(np.mean(ndvi_proxy))
        mean_ndwi = float(np.mean(ndwi_proxy))

        if any(w_word in q for w_word in ["flood", "submerged", "water", "river", "reservoir", "lake"]):
            water_metrics = estimate_spatial_metrics(water_mask, gsd_meters=gsd_m)
            conf = round(float(np.clip(0.75 + 0.20 * spectral_contrast, 0.72, 0.96)), 3)
            area_ha = water_metrics["area_hectares"]
            cov_pct = water_metrics["coverage_percentage"]
            scale_str = f"about {area_ha:.1f} hectares" if is_georef else f"{water_metrics['pixel_count']:,} pixels"

            text_ans = (
                f"The blue highlighted areas indicate surface water bodies covering {scale_str} "
                f"({cov_pct:.1f}% of the scene). Low-lying drainage channels and water surfaces show high blue-to-red spectral ratio."
            )
            if top_class_str:
                text_ans += f" Neural land-cover classification: {top_class_str}."
            bullets = [
                f"Detected water footprint: {scale_str} ({cov_pct:.1f}%).",
                "Blue highlighted pixels mark rivers, lakes, or potential flooded basins.",
                f"Spectral separation confidence: {conf:.0%}."
            ]
            overlay = create_color_mask_overlay(img, water_mask, color_rgb=(0, 140, 255), alpha=0.55)
            overlay_type = "segmentation_mask"
            metrics = water_metrics

        elif any(u_word in q for u_word in ["urban", "built", "settlement", "building", "structure", "city", "industrial"]):
            urban_metrics = estimate_spatial_metrics(urban_mask, gsd_meters=gsd_m)
            conf = round(float(np.clip(0.74 + 0.19 * spectral_contrast, 0.70, 0.95)), 3)
            area_ha = urban_metrics["area_hectares"]
            scale_str = f"about {area_ha:.1f} hectares" if is_georef else f"{urban_metrics['pixel_count']:,} pixels"

            text_ans = (
                f"The golden-amber highlighted areas show likely buildings, roads, and bright impervious structures covering {scale_str} "
                f"({urban_metrics['coverage_percentage']:.1f}% of the area)."
            )
            if top_class_str:
                text_ans += f" Neural land-cover classification: {top_class_str}."
            bullets = [
                f"Built-up / bright surface footprint: {scale_str}.",
                "Golden-amber pixels mark roofs, paved corridors, and concrete yards.",
                "Derived from high brightness and low vegetation index signatures."
            ]
            overlay = create_color_mask_overlay(img, urban_mask, color_rgb=(255, 180, 0), alpha=0.50)
            overlay_type = "segmentation_mask"
            metrics = urban_metrics

        elif any(v_word in q for v_word in ["vegetation", "crop", "forest", "agriculture", "farm", "green"]):
            veg_metrics = estimate_spatial_metrics(veg_mask, gsd_meters=gsd_m)
            conf = round(float(np.clip(0.75 + 0.19 * spectral_contrast, 0.72, 0.95)), 3)
            area_ha = veg_metrics["area_hectares"]
            scale_str = f"about {area_ha:.1f} hectares" if is_georef else f"{veg_metrics['pixel_count']:,} pixels"

            text_ans = (
                f"The green highlighted areas indicate active crops, trees, and vegetative canopy covering {scale_str} "
                f"({veg_metrics['coverage_percentage']:.1f}% of the scene)."
            )
            if top_class_str:
                text_ans += f" Neural land-cover classification: {top_class_str}."
            bullets = [
                f"Vegetative land cover: {scale_str} ({veg_metrics['coverage_percentage']:.1f}%).",
                "Green pixels indicate positive green-red chlorophyll reflectance contrast.",
                "Non-vegetated zones remain unshaded for clear ground comparison."
            ]
            overlay = create_color_mask_overlay(img, veg_mask, color_rgb=(34, 197, 94), alpha=0.50)
            overlay_type = "segmentation_mask"
            metrics = veg_metrics

        else:
            water_cov = float(np.mean(water_mask)) * 100.0
            veg_cov = float(np.mean(veg_mask)) * 100.0
            urb_cov = float(np.mean(urban_mask)) * 100.0
            conf = round(float(np.clip(0.72 + 0.20 * spectral_contrast, 0.68, 0.94)), 3)

            dominant = "Green agricultural land" if veg_cov >= max(water_cov, urb_cov) else (
                "Water bodies" if water_cov >= urb_cov else "Buildings and built-up land"
            )
            text_ans = (
                f"This satellite scene is mainly composed of {dominant.lower()}. "
                f"Breakdown: {veg_cov:.1f}% vegetation/crops, {urb_cov:.1f}% built-up/bright surfaces, and {water_cov:.1f}% water bodies."
            )
            if top_class_str:
                text_ans += f" Top neural adapter classes: {top_class_str}."
            bullets = [
                f"Main landscape type: {dominant}.",
                f"Green crops & trees: {veg_cov:.1f}% of the area.",
                f"Buildings & roads: {urb_cov:.1f}% of the area.",
                f"Water bodies: {water_cov:.1f}% of the area."
            ]
            overlay = create_color_mask_overlay(img, veg_mask, color_rgb=(34, 197, 94), alpha=0.35)
            overlay = create_color_mask_overlay(overlay, water_mask, color_rgb=(0, 140, 255), alpha=0.45)
            overlay_type = "segmentation_mask"
            metrics = {
                "veg_pct": round(veg_cov, 2),
                "urban_pct": round(urb_cov, 2),
                "water_pct": round(water_cov, 2),
                "gsd_meters": gsd_m,
            }

        overlay_b64 = numpy_to_base64(overlay)
        elapsed_ms = (time.perf_counter() - start_t) * 1000.0

        tool_params = {
            "mean_ndvi_proxy": round(mean_ndvi, 3),
            "mean_ndwi_proxy": round(mean_ndwi, 3),
            "gsd_meters": gsd_m,
            "is_georeferenced": is_georef,
            "spectral_contrast": round(spectral_contrast, 3),
            "spectral_bands_evaluated": ["Red", "Green", "Blue"]
        }
        if top_classes:
            tool_params["bigearthnet_adapted_classes"] = top_classes

        return ToolResult(
            tool_name=self.name,
            task_type=self.task_type,
            text_output=text_ans,
            visual_overlay_b64=overlay_b64,
            visual_overlay_type=overlay_type,
            confidence=conf,
            execution_time_ms=round(elapsed_ms, 2),
            parameters=tool_params,
            metric_summary=metrics,
            summary_bullet_points=bullets
        )
