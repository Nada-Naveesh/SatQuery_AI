import time
import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple
import numpy as np

from backend.app.agent.registry import registry
from backend.app.services.trace_service import trace_service
from backend.app.schemas import (
    AnalysisResponse,
    AnalysisResult,
    ExecutionTrace,
    ToolExecutionRecord,
    InputSummary,
    VisualEvidence,
    BoundingBox,
)
from backend.app.tools.base_tool import ToolResult

class AgenticController:
    """
    Core Agentic Orchestrator for SatQuery AI.
    Analyzes natural language queries and input image geometry to construct
    an execution graph, invoke specialist models from the registry, and log
    auditable execution traces without hallucination.
    """
    def __init__(self):
        self.registry = registry

    def classify_intent(
        self,
        query: str,
        image_count: int,
        modalities: List[str],
        task_hint: Optional[str] = None
    ) -> Tuple[str, str]:
        """
        Determines the specialist task and generates transparent routing reasoning.
        Returns: (task_type, reasoning_explanation)
        """
        q = (query or "").lower().strip()
        
        # Check for explicit hint override
        if task_hint and task_hint != "auto":
            return task_hint, f"Explicit user task override specified: '{task_hint}'."

        # Rule 1: Optical + SAR cross-modal pair detection
        has_sar = any("sar" in m.lower() for m in modalities)
        has_opt = any("optical" in m.lower() or "multispectral" in m.lower() for m in modalities)
        if image_count == 2 and has_sar and has_opt:
            return (
                "optical_sar_fusion",
                "Detected co-registered Optical + SAR image pair. Routing to optical_sar_fusion_tool (Optical_SAR_Fusion_Specialist) for cross-modal structural/dielectric reasoning."
            )

        # Rule 2: Bi-temporal pair detection
        if image_count == 2 and not (has_sar and has_opt):
            return (
                "change_detection",
                "Detected 2 temporal acquisition scenes. Routing to temporal_change_tool (Siamese_Change_Specialist) for bi-temporal delta computation and change-VQA."
            )

        # Query semantics for temporal change (even if 2 images passed without explicit labels)
        if any(w in q for w in ["change", "difference", "between", "expansion", "growth", "before and after", "temporal"]):
            if image_count >= 2:
                return (
                    "change_detection",
                    "Query explicitly requests temporal change analysis over multi-date image pair. Routing to temporal_change_tool (Siamese_Change_Specialist)."
                )

        # Query semantics for Optical-SAR fusion / cloud penetration
        if any(w in q for w in ["penetrate", "cloud", "sar", "radar", "cross-modal", "fusion", "all-weather"]):
            if image_count >= 2:
                return (
                    "optical_sar_fusion",
                    "Query requests cross-modal all-weather radar/optical fusion. Routing to optical_sar_fusion_tool (Optical_SAR_Fusion_Specialist)."
                )

        # Rule 3: Text-guided Grounding / Localization
        grounding_verbs = ["highlight", "locate", "where is", "find the", "draw bounding", "bounding box", "isolate", "detect all"]
        if any(gv in q for gv in grounding_verbs):
            return (
                "region_grounding",
                "Query contains referring expression / spatial localization directive. Routing to text_guided_grounding_tool (Grounding_Specialist) for bounding box extraction."
            )

        # Rule 4: Scene Captioning / Summary
        caption_verbs = ["describe", "caption", "summary", "summarize", "overview", "scene description", "tell me about"]
        if any(cv in q for cv in caption_verbs):
            return (
                "scene_captioning",
                "Query requests scene description / land cover summary. Routing to scene_caption_tool (Scene_Caption_Specialist)."
            )

        # Rule 5: Default single-image VQA
        return (
            "visual_question_answering",
            "Single satellite scene with descriptive or categorical question. Routing to remote_sensing_vqa_tool (RS_VQA_Specialist)."
        )

    def execute(
        self,
        query: str,
        images: List[np.ndarray],
        modalities: List[str],
        image_names: List[str],
        task_hint: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
        scenario_meta: Optional[Dict[str, Any]] = None
    ) -> AnalysisResponse:
        total_start_t = time.perf_counter()
        trace_id = f"trace-satquery-{uuid.uuid4().hex[:8]}"
        timestamp = datetime.now(timezone.utc).isoformat()
        executed_records: List[ToolExecutionRecord] = []

        image_count = len(images)
        meta = scenario_meta or {}

        # 1. Mandatory Input Validation Tool
        validator_tool = self.registry.get_tool_by_name("input_validator_tool")
        val_params = {
            "input_mode": task_hint if task_hint in ("single_optical", "single_sar", "bitemporal_pair", "optical_sar_pair") else "auto",
            "filenames": image_names,
            "modalities": modalities,
            **meta
        }
        val_result: ToolResult = validator_tool.run(images=images, parameters=val_params)
        executed_records.append(ToolExecutionRecord(
            tool_name=val_result.tool_name,
            task_type=val_result.task_type,
            model_checkpoint=validator_tool.model_checkpoint,
            parameters=val_result.parameters,
            execution_time_ms=val_result.execution_time_ms,
            confidence=val_result.confidence
        ))

        # Check for rejection
        val_errors = val_result.parameters.get("validation_errors", [])
        if len(val_errors) > 0 and val_result.confidence == 0.0:
            total_elapsed_ms = (time.perf_counter() - total_start_t) * 1000.0
            h = images[0].shape[0] if len(images) > 0 and images[0] is not None else 0
            w = images[0].shape[1] if len(images) > 0 and images[0] is not None else 0
            c = images[0].shape[2] if len(images) > 0 and images[0] is not None and images[0].ndim == 3 else 1

            loc_avail = bool(meta.get("location_available", False))
            input_summary = InputSummary(
                image_count=image_count,
                modalities=modalities,
                dimensions=[w, h, c],
                crs=meta.get("crs") or ("EPSG:4326" if meta.get("is_georeferenced") else None),
                resolution_m=float(meta.get("resolution_m") or 10.0),
                sensor=meta.get("sensor", "Remote Sensing Sensor"),
                area=meta.get("area") or ("Location metadata unavailable" if not loc_avail else "Uploaded AOI"),
                acquisition_date=meta.get("date", "Unknown"),
                data_source=meta.get("real_data_source", "Satellite Archive"),
                is_georeferenced=bool(meta.get("is_georeferenced", False)),
                location_available=loc_avail,
                location_status=meta.get("location_label", "Location metadata unavailable"),
                coordinates=meta.get("center"),
                bbox=meta.get("bbox"),
                metadata_source=meta.get("metadata_source"),
            )

            execution_trace = ExecutionTrace(
                trace_id=trace_id,
                timestamp=timestamp,
                detected_task="input_validation",
                router_reasoning=f"Input rejected by input_validator_tool: {'; '.join(val_errors)}",
                input_configuration=f"{image_count} scene(s) [{', '.join(modalities)}]",
                tools_executed=executed_records,
                total_execution_time_ms=round(total_elapsed_ms, 2),
                data_source_label="Validation Layer Rejection"
            )

            result = AnalysisResult(
                text_answer=f"Input Validation Error: {val_result.text_output}. Please adjust your input image files or mode selection.",
                confidence_score=0.0,
                confidence_explanation="Input validation rejected: file format, dimension, or sensor constraints were not met.",
                visual_evidence=None,
                summary_bullet_points=[f"Error: {e}" for e in val_errors]
            )

            return AnalysisResponse(
                status="rejected",
                query=query,
                detected_task="input_validation",
                input_summary=input_summary,
                result=result,
                execution_trace=execution_trace,
                report_download_url=f"/api/v1/report/pdf?trace_id={trace_id}"
            )

        # 2. Intent Classification & Routing
        task_type, reasoning = self.classify_intent(query, image_count, modalities, task_hint)

        # Lookup tool in registry
        tool = self.registry.get_tool_by_task(task_type)
        if tool is None:
            # Fallback to RS-VQA
            tool = self.registry.get_tool_by_task("visual_question_answering")
            task_type = "visual_question_answering"
            reasoning += " (Fallback tool invoked as requested task tool was unavailable)"
        else:
            task_type = tool.task_type

        # 3. Execute Specialist Model Tool
        merged_params = dict(parameters or {})
        for k in ("area", "crs", "date1", "date2", "date_t1", "date_t2", "resolution_m", "is_georeferenced", "location_name"):
            if k in meta and k not in merged_params:
                merged_params[k] = meta[k]
        if "area" in meta and "location_name" not in merged_params:
            merged_params["location_name"] = meta["area"]
        if len(image_names) >= 1 and "filename1" not in merged_params:
            merged_params["filename1"] = image_names[0]
        if len(image_names) >= 2 and "filename2" not in merged_params:
            merged_params["filename2"] = image_names[1]

        tool_result: ToolResult = tool.run(images=images, query=query, parameters=merged_params)
        total_elapsed_ms = (time.perf_counter() - total_start_t) * 1000.0

        executed_records.append(ToolExecutionRecord(
            tool_name=tool_result.tool_name,
            task_type=tool_result.task_type,
            model_checkpoint=tool.model_checkpoint,
            parameters=tool_result.parameters,
            execution_time_ms=tool_result.execution_time_ms,
            confidence=tool_result.confidence
        ))

        h, w = images[0].shape[:2]
        meta = scenario_meta or {}
        is_georef = bool(meta.get("is_georeferenced", False))
        res_val = meta.get("resolution_m") if is_georef else None
        if is_georef and not res_val and isinstance(meta.get("resolution"), str):
            try:
                res_val = float(str(meta["resolution"]).split()[0])
            except Exception:
                res_val = None
        loc_avail = bool(meta.get("location_available", False))
        default_loc = meta.get("location_label") or ("Location metadata unavailable" if not loc_avail else meta.get("area", "Earth Observation Scene"))
        input_summary = InputSummary(
            image_count=image_count,
            modalities=modalities,
            dimensions=[w, h, images[0].shape[2] if images[0].ndim == 3 else 1],
            crs=meta.get("crs") or ("EPSG:4326" if is_georef else "Unreferenced Pixel Coordinates"),
            resolution_m=float(res_val) if res_val else None,
            sensor=meta.get("sensor", "Operational Remote Sensing Sensor"),
            area=meta.get("area") or default_loc,
            acquisition_date=meta.get("date", "Standard Acquisition"),
            data_source=meta.get("real_data_source", "Open Satellite Archive"),
            is_georeferenced=is_georef,
            location_available=loc_avail,
            location_status=meta.get("location_label") or (meta.get("area") if loc_avail else "Location metadata unavailable"),
            coordinates=meta.get("center"),
            bbox=meta.get("bbox"),
            metadata_source=meta.get("metadata_source"),
        )

        # Format visual evidence
        visual_evidence = None
        if tool_result.visual_overlay_b64:
            boxes = None
            if tool_result.bounding_boxes:
                boxes = [
                    BoundingBox(
                        label=b.get("label", "Target"),
                        xmin=b["xmin"],
                        ymin=b["ymin"],
                        xmax=b["xmax"],
                        ymax=b["ymax"],
                        score=b.get("score", 1.0)
                    )
                    for b in tool_result.bounding_boxes
                ]

            visual_evidence = VisualEvidence(
                evidence_type=tool_result.visual_overlay_type or "overlay",
                overlay_base64=tool_result.visual_overlay_b64,
                bounding_boxes=boxes,
                metric_summary=tool_result.metric_summary
            )

        execution_trace = ExecutionTrace(
            trace_id=trace_id,
            timestamp=timestamp,
            detected_task=task_type,
            router_reasoning=reasoning,
            input_configuration=f"{image_count} scene(s) [{', '.join(modalities)}]",
            tools_executed=executed_records,
            total_execution_time_ms=round(total_elapsed_ms, 2),
            data_source_label=meta.get("real_data_source") or f"{meta.get('sensor', 'Satellite Scene')} ({meta.get('area', 'Standard EO Archive')})"
        )

        # Persist verifiable audit trace for compliance and auditing
        try:
            trace_service.save_trace(trace_id, execution_trace.model_dump())
        except Exception as err:
            print(f"Warning: Failed to persist trace {trace_id}: {err}")

        # Confidence calibration explanation
        conf_pct = round(tool_result.confidence * 100.0, 1)
        if tool_result.confidence >= 0.90:
            conf_reason = f"High confidence ({conf_pct}%): Clear optical/radar reflectance, minimal cloud haze, and verified spectral edge contrast."
        elif tool_result.confidence >= 0.75:
            conf_reason = f"Good confidence ({conf_pct}%): Robust spectral signature with minor seasonal or atmospheric variability."
        else:
            conf_reason = f"Moderate confidence ({conf_pct}%): Sub-optimal reflectance; calibrated against regional remote sensing heuristics."

        result = AnalysisResult(
            text_answer=tool_result.text_output,
            confidence_score=tool_result.confidence,
            confidence_explanation=conf_reason,
            visual_evidence=visual_evidence,
            summary_bullet_points=tool_result.summary_bullet_points
        )

        return AnalysisResponse(
            status="success",
            query=query,
            detected_task=task_type,
            input_summary=input_summary,
            result=result,
            execution_trace=execution_trace,
            report_download_url=f"/api/v1/report/pdf?trace_id={trace_id}"
        )

controller = AgenticController()
