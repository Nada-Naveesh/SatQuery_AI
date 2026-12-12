import time
from typing import Dict, Any, List, Optional
import numpy as np
from scipy import ndimage

from backend.app.tools.base_tool import BaseSpecialistTool, ToolResult
from backend.app.utils.image_io import (
    numpy_to_base64,
    draw_boxes_on_image,
    create_color_mask_overlay
)
from backend.app.utils.geo_utils import estimate_spatial_metrics, ensure_rgb_array


class TextGuidedGroundingTool(BaseSpecialistTool):
    """
    Text-Guided Region Grounding & Object Localization Tool.
    Detects spatial regions corresponding to referring expressions in remote-sensing scenes
    and outputs normalized bounding boxes + GeoJSON Polygon FeatureCollection.
    """
    @property
    def name(self) -> str:
        return "text_guided_grounding_tool"

    @property
    def task_type(self) -> str:
        return "region_grounding"

    @property
    def model_checkpoint(self) -> str:
        return "spectral-connected-component-grounder-v2"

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
        h, w = img.shape[:2]

        r = img[:, :, 0].astype(np.float32) / 255.0
        g = img[:, :, 1].astype(np.float32) / 255.0
        b = img[:, :, 2].astype(np.float32) / 255.0
        brightness = (r + g + b) / 3.0

        # Detect candidate mask based on expression target
        if any(w_word in q for w_word in ["water", "flood", "submerged", "reservoir", "lake", "river"]):
            target_name = "Water Reservoir / Submerged Body"
            category = "water"
            is_water_cand = (brightness < 0.48) & (b > r * 0.90) & (g < b * 1.35)
            ndwi = np.where(is_water_cand, (b - r) / (b + r + 1e-5), -0.3)
            binary_mask = (ndwi > 0.03) & (brightness < 0.65)
            box_color = (6, 182, 212)
        elif any(u_word in q for u_word in ["tank", "industrial", "building", "structure", "facility", "settlement"]):
            target_name = "Industrial / Built Structure"
            category = "builtup"
            ndvi = (g - r) / (g + r + 1e-5)
            binary_mask = (brightness > 0.62) & (ndvi < 0.12)
            box_color = (239, 68, 68)
        elif any(f_word in q for f_word in ["crop", "parcel", "field", "farm", "vegetation", "agriculture"]):
            target_name = "Agricultural Parcel"
            category = "veg"
            ndvi = (g - r) / (g + r + 1e-5)
            binary_mask = (ndvi > 0.08)
            box_color = (34, 197, 94)
        else:
            target_name = "Salient Target Feature"
            category = "builtup"
            grad_x = np.abs(np.diff(img.astype(np.float32), axis=1, prepend=img[:, :1].astype(np.float32)))
            grad_y = np.abs(np.diff(img.astype(np.float32), axis=0, prepend=img[:1, :].astype(np.float32)))
            saliency = (grad_x + grad_y).mean(axis=2)
            binary_mask = saliency > np.percentile(saliency, 80)
            box_color = (244, 63, 94)

        # Morphological cleanup & connected component bounding box extraction
        struct = ndimage.generate_binary_structure(2, 2)
        cleaned = ndimage.binary_opening(binary_mask, structure=np.ones((3, 3), dtype=bool))
        if np.any(cleaned):
            binary_mask = cleaned

        labeled, _ = ndimage.label(binary_mask, structure=struct)
        objects = ndimage.find_objects(labeled)
        candidate_boxes = []
        min_area = max(36, int((h * w) * 0.002))

        for loc in objects:
            if loc is None:
                continue
            slice_y, slice_x = loc
            area = (slice_y.stop - slice_y.start) * (slice_x.stop - slice_x.start)
            if area >= min_area:
                score = round(float(np.clip(0.78 + 0.18 * np.sqrt(area / max(1, h * w)), 0.72, 0.96)), 3)
                candidate_boxes.append((area, {
                    "label": target_name,
                    "xmin": int(slice_x.start),
                    "ymin": int(slice_y.start),
                    "xmax": int(slice_x.stop),
                    "ymax": int(slice_y.stop),
                    "score": score
                }))

        candidate_boxes.sort(key=lambda x: x[0], reverse=True)
        boxes = []
        for idx, (_, b) in enumerate(candidate_boxes[:6]):
            b["label"] = f"{target_name} #{idx+1}"
            boxes.append(b)

        overlay_mask = create_color_mask_overlay(img, binary_mask, color_rgb=box_color, alpha=0.35)
        overlay_final = draw_boxes_on_image(overlay_mask, boxes, color_rgb=box_color, thickness=3)
        overlay_b64 = numpy_to_base64(overlay_final)

        metrics = estimate_spatial_metrics(binary_mask, gsd_meters=gsd_m)
        metrics["detected_regions"] = [
            {
                "category": category,
                "label": b["label"],
                "ymin_norm": round(b["ymin"] / max(1, h), 4),
                "xmin_norm": round(b["xmin"] / max(1, w), 4),
                "ymax_norm": round(b["ymax"] / max(1, h), 4),
                "xmax_norm": round(b["xmax"] / max(1, w), 4),
                "score": b["score"],
                "area_ha": round(((b["xmax"] - b["xmin"]) * (b["ymax"] - b["ymin"]) * (gsd_m * gsd_m)) / 10000.0, 2)
            }
            for b in boxes
        ]

        elapsed_ms = (time.perf_counter() - start_t) * 1000.0
        mean_conf = round(float(np.mean([b["score"] for b in boxes])), 3) if boxes else 0.55

        if boxes:
            scale_str = f"approximately {metrics['area_hectares']:.1f} hectares" if is_georef else f"{metrics['pixel_count']:,} pixels"
            text_ans = (
                f"Found {len(boxes)} region(s) matching '{target_name}'. "
                f"Highlighted boxes mark these detections, covering {scale_str} "
                f"({metrics['coverage_percentage']:.1f}% of the image)."
            )
        else:
            text_ans = (
                f"No contiguous region above minimum mapping unit matched '{target_name}' in this image."
            )

        bullets = [
            f"Identified {len(boxes)} matching region(s) above {min_area} px threshold.",
            f"Target category: {target_name}.",
            f"Total footprint: {metrics['area_hectares']:.1f} ha ({metrics['coverage_percentage']:.1f}%)" if is_georef else f"Total pixels: {metrics['pixel_count']:,}",
        ]

        geojson_features = [
            {
                "type": "Feature",
                "properties": {
                    "label": b["label"],
                    "confidence_score": b["score"],
                    "area_pixels": (b["xmax"] - b["xmin"]) * (b["ymax"] - b["ymin"])
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [b["xmin"], b["ymin"]],
                        [b["xmax"], b["ymin"]],
                        [b["xmax"], b["ymax"]],
                        [b["xmin"], b["ymax"]],
                        [b["xmin"], b["ymin"]]
                    ]]
                }
            }
            for b in boxes
        ]

        geojson_payload = {
            "type": "FeatureCollection",
            "coordinate_space": "pixel_coordinates",
            "warning": "Polygons are expressed in image pixel coordinates [xmin, ymin, xmax, ymax], not geographic WGS84 lat/lon.",
            "features": geojson_features
        }

        return ToolResult(
            tool_name=self.name,
            task_type=self.task_type,
            text_output=text_ans,
            visual_overlay_b64=overlay_b64,
            visual_overlay_type="bounding_boxes",
            bounding_boxes=boxes,
            confidence=mean_conf,
            execution_time_ms=round(elapsed_ms, 2),
            parameters={
                "query_target": q,
                "detected_objects": len(boxes),
                "min_component_pixels": min_area,
                "gsd_meters": gsd_m,
                "is_georeferenced": is_georef,
                "geojson_feature_collection": geojson_payload
            },
            metric_summary=metrics,
            summary_bullet_points=bullets
        )
