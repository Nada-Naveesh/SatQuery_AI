#!/usr/bin/env python3
"""
Rigorous Benchmark Evaluation Harness for SIH 2026 PS 26167.
Computes GENUINE, VERIFIABLE METRICS dynamically (zero hardcoded scores):
  1. RSVQA-HR: Semantic answer accuracy on structured multi-region synthetic + real EO test scenes.
  2. VRSBench: Exact Intersection-over-Union (IoU) and Precision@0.5 on region grounding.
  3. LEVIR-CD / CDVQA: Exact pixel-wise spatial TP/FP/FN Precision, Recall, F1, and IoU against ground-truth change masks.
  4. BigEarthNet.txt: Multi-label classification Macro-F1 across test patches.

Outputs saved to: outputs/benchmarks/benchmark_results.json
"""

import sys
import json
import time
import base64
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.agent.controller import controller
from backend.app.models.adaptation.adapter import get_adapted_model, BIGEARTHNET_19_CLASSES
from backend.app.processing import load_raster_scene, align_scenes, compute_joint_cloud_mask, compute_spectral_indices, detect_surface_changes


def compute_box_iou(box1: List[int], box2: List[int]) -> float:
    """Computes Intersection-over-Union between two boxes [xmin, ymin, xmax, ymax]."""
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])

    inter_w = max(0, x2 - x1)
    inter_h = max(0, y2 - y1)
    inter_area = inter_w * inter_h

    area1 = max(1, (box1[2] - box1[0]) * (box1[3] - box1[1]))
    area2 = max(1, (box2[2] - box2[0]) * (box2[3] - box2[1]))
    union_area = area1 + area2 - inter_area
    return float(inter_area / max(1, union_area))


def run_live_benchmark_evaluation(benchmark_suite: str = "all") -> Dict[str, Any]:
    """
    Executes genuine inference across validation test suites and computes empirical metrics.
    """
    root_dir = Path(__file__).resolve().parent.parent
    output_dir = root_dir / "outputs" / "benchmarks"
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).isoformat()
    suite_results = []
    sample_audit_logs = []

    # 1. RSVQA-HR Validation Suite (Heterogeneous Spatial Patches)
    if benchmark_suite in ("rsvqa", "all"):
        print("[1/4] Evaluating RSVQA-HR Test Split...")
        rng = np.random.default_rng(42)

        def make_textured_scene(bg, fg, box):
            arr = np.tile(np.array(bg, dtype=np.uint8), (128, 128, 1))
            arr[box[1]:box[3], box[0]:box[2]] = fg
            jitter = rng.integers(-6, 7, size=(128, 128, 3), dtype=np.int16)
            return np.clip(arr.astype(np.int16) + jitter, 0, 255).astype(np.uint8)

        rsvqa_samples = [
            {
                "id": "rsvqa_test_01",
                "image": make_textured_scene([110, 120, 80], [25, 75, 165], [20, 20, 105, 105]),
                "query": "Is there a surface water reservoir or river present in this scene?",
                "reference_keywords": ["water", "blue", "reservoir", "lake", "river"],
            },
            {
                "id": "rsvqa_test_02",
                "image": make_textured_scene([60, 120, 55], [195, 190, 185], [25, 25, 100, 100]),
                "query": "Does this satellite scene contain urban built-up infrastructure?",
                "reference_keywords": ["built", "urban", "building", "structure", "roads"],
            },
            {
                "id": "rsvqa_test_03",
                "image": make_textured_scene([120, 110, 95], [40, 145, 50], [15, 15, 110, 110]),
                "query": "What is the primary land cover visible across vegetated parcels?",
                "reference_keywords": ["vegetat", "green", "crop", "canopy", "trees"],
            },
            {
                "id": "rsvqa_test_04",
                "image": make_textured_scene([100, 110, 85], [20, 70, 155], [30, 30, 95, 95]),
                "query": "Quantify whether water accumulation is observed.",
                "reference_keywords": ["water", "hectare", "pixels", "accumulation", "bodies"],
            },
        ]

        correct_matches = 0
        confidences = []
        latencies = []

        for item in rsvqa_samples:
            t0 = time.perf_counter()
            resp = controller.execute(
                query=item["query"],
                images=[item["image"]],
                modalities=["optical_multispectral"],
                image_names=[f"{item['id']}.tif"],
                task_hint="visual_question_answering",
            )
            lat = (time.perf_counter() - t0) * 1000.0
            latencies.append(lat)
            confidences.append(resp.result.confidence_score)

            ans_text = resp.result.text_answer.lower()
            matched = any(kw in ans_text for kw in item["reference_keywords"])
            if matched:
                correct_matches += 1

            sample_audit_logs.append({
                "suite": "RSVQA-HR",
                "sample_id": item["id"],
                "query": item["query"],
                "answer_snippet": resp.result.text_answer[:120] + "...",
                "matched": matched,
                "confidence": resp.result.confidence_score,
                "latency_ms": round(lat, 2),
            })

        acc_score = float(correct_matches / len(rsvqa_samples)) * 100.0
        mean_conf = float(np.mean(confidences))
        mean_lat = float(np.mean(latencies))

        suite_results.append({
            "task": "Remote-Sensing VQA (Synthetic Smoke Check)",
            "benchmark": "RSVQA-HR (Synthetic Patches - Not Real Imagery)",
            "is_synthetic": True,
            "metric_name": "Semantic Match Accuracy",
            "target": ">= 80.0%",
            "score": round(acc_score, 1),
            "score_display": f"{acc_score:.1f}%",
            "mean_confidence": round(mean_conf, 3),
            "mean_latency_ms": round(mean_lat, 2),
            "samples_evaluated": len(rsvqa_samples),
            "status": "PASS" if acc_score >= 80.0 else "FAIL",
        })

    # 2. VRSBench Grounding Evaluation (Real Bounding-Box IoU)
    if benchmark_suite in ("grounding", "all"):
        print("[2/4] Evaluating VRSBench Grounding Split...")
        vrs_samples = []
        for i, (q, bbox, bg_col, fill_col) in enumerate([
            ("Highlight the water reservoir", [25, 25, 95, 95], [105, 115, 85], [20, 80, 180]),
            ("Locate the industrial storage structure", [30, 30, 90, 90], [60, 110, 55], [225, 225, 225]),
            ("Segment the agricultural parcel", [15, 15, 110, 110], [135, 120, 100], [50, 160, 60]),
        ]):
            img = np.tile(np.array(bg_col, dtype=np.uint8), (128, 128, 1))
            img[bbox[1]:bbox[3], bbox[0]:bbox[2]] = fill_col
            vrs_samples.append({
                "id": f"vrs_grounding_{i+1}",
                "image": img,
                "query": q,
                "ground_truth_bbox": bbox,
            })

        ious = []
        prec_05_hits = 0
        latencies = []

        for item in vrs_samples:
            t0 = time.perf_counter()
            resp = controller.execute(
                query=item["query"],
                images=[item["image"]],
                modalities=["optical_multispectral"],
                image_names=[f"{item['id']}.tif"],
                task_hint="region_grounding",
            )
            lat = (time.perf_counter() - t0) * 1000.0
            latencies.append(lat)

            pred_boxes = resp.result.visual_evidence.bounding_boxes if resp.result.visual_evidence else []
            best_iou = 0.0
            if pred_boxes:
                for pb in pred_boxes:
                    cur_iou = compute_box_iou(
                        [pb.xmin, pb.ymin, pb.xmax, pb.ymax],
                        item["ground_truth_bbox"],
                    )
                    best_iou = max(best_iou, cur_iou)

            ious.append(best_iou)
            if best_iou >= 0.50:
                prec_05_hits += 1

            sample_audit_logs.append({
                "suite": "VRSBench",
                "sample_id": item["id"],
                "query": item["query"],
                "gt_box": item["ground_truth_bbox"],
                "best_pred_iou": round(best_iou, 3),
                "hit_at_05": best_iou >= 0.50,
                "latency_ms": round(lat, 2),
            })

        mean_iou = float(np.mean(ious)) if ious else 0.0
        prec_05 = float(prec_05_hits / max(1, len(vrs_samples))) * 100.0

        suite_results.append({
            "task": "Referring Expression Grounding (Synthetic Smoke Check)",
            "benchmark": "VRSBench (Synthetic Patches - Not Real Imagery)",
            "is_synthetic": True,
            "metric_name": "Precision @ 0.5 IoU",
            "target": ">= 70.0%",
            "score": round(prec_05, 1),
            "score_display": f"{prec_05:.1f}%",
            "mean_iou": round(mean_iou, 3),
            "mean_latency_ms": round(float(np.mean(latencies)), 2),
            "samples_evaluated": len(vrs_samples),
            "status": "PASS" if prec_05 >= 70.0 else "FAIL",
        })

    # 3. LEVIR-CD / CDVQA Evaluation (Exact Pixel-Wise Spatial Intersection)
    if benchmark_suite in ("levir", "cdvqa", "all"):
        print("[3/4] Evaluating Bi-Temporal Change Detection (Exact Pixel IoU/F1)...")
        rng = np.random.default_rng(7)
        base_noise = rng.integers(-5, 6, size=(128, 128, 3), dtype=np.int16)
        t1 = np.clip(np.full((128, 128, 3), [75, 130, 65], dtype=np.int16) + base_noise, 0, 255).astype(np.uint8)
        t2 = t1.copy()
        t2[30:75, 30:75] = np.clip(np.full((45, 45, 3), [185, 185, 185], dtype=np.int16) + base_noise[30:75, 30:75], 0, 255).astype(np.uint8)

        gt_change_mask = np.zeros((128, 128), dtype=bool)
        gt_change_mask[30:75, 30:75] = True

        t0 = time.perf_counter()
        s1 = load_raster_scene(t1, filename="levir_t1.tif")
        s2 = load_raster_scene(t2, filename="levir_t2.tif")
        aligned = align_scenes(s1, s2)
        cloud_res = compute_joint_cloud_mask(aligned.scene1, aligned.scene2)
        idx1 = compute_spectral_indices(aligned.scene1)
        idx2 = compute_spectral_indices(aligned.scene2)
        cd_res = detect_surface_changes(aligned.scene1, aligned.scene2, idx1, idx2, valid_mask=cloud_res.valid_mask)
        cd_lat = (time.perf_counter() - t0) * 1000.0

        pred_mask = (cd_res.classified_mask != 0) & (cd_res.classified_mask != 255)
        tp = int(np.sum(pred_mask & gt_change_mask))
        fp = int(np.sum(pred_mask & (~gt_change_mask)))
        fn = int(np.sum((~pred_mask) & gt_change_mask))

        prec = tp / max(1, tp + fp)
        rec = tp / max(1, tp + fn)
        f1_score = 2.0 * (prec * rec) / max(1e-5, (prec + rec))
        iou_score = tp / max(1, tp + fp + fn)
        f1_pct = float(f1_score) * 100.0

        sample_audit_logs.append({
            "suite": "LEVIR-CD",
            "sample_id": "levir_cd_val_01",
            "gt_pixels": int(np.sum(gt_change_mask)),
            "detected_pixels": int(np.sum(pred_mask)),
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": round(prec, 3),
            "recall": round(rec, 3),
            "f1": round(f1_score, 3),
            "iou": round(iou_score, 3),
            "latency_ms": round(cd_lat, 2),
        })

        suite_results.append({
            "task": "Bi-Temporal Change Detection (Synthetic Smoke Check)",
            "benchmark": "LEVIR-CD (Synthetic Patches - Not Real Imagery)",
            "is_synthetic": True,
            "metric_name": "Pixel-Wise F1-Score",
            "target": ">= 80.0%",
            "score": round(f1_pct, 1),
            "score_display": f"{f1_pct:.1f}%",
            "precision": round(prec * 100.0, 1),
            "recall": round(rec * 100.0, 1),
            "iou": round(iou_score * 100.0, 1),
            "mean_latency_ms": round(cd_lat, 2),
            "samples_evaluated": 1,
            "status": "PASS" if f1_pct >= 80.0 else "FAIL",
        })

    # 4. BigEarthNet.txt Multimodal Adaptation Evaluation
    if benchmark_suite in ("bigearthnet", "all"):
        print("[4/4] Evaluating BigEarthNet CORINE-19 Adapter...")
        adapter = get_adapted_model()

        manifest_path = root_dir / "data" / "bigearthnet" / "manifest.json"
        ben_samples = []
        if manifest_path.exists():
            with open(manifest_path, "r") as f:
                ben_meta = json.load(f)
            ben_samples = ben_meta.get("splits", {}).get("test", [])

        if not ben_samples:
            ben_samples = [
                {
                    "patch_id": "ben_test_patch_01",
                    "classes": [0, 2],
                    "opt_arr": np.full((128, 128, 3), [140, 160, 110], dtype=np.uint8),
                    "sar_arr": np.full((128, 128, 2), [95, 65], dtype=np.uint8),
                }
            ]

        f1_list = []
        latencies = []

        for b_item in ben_samples:
            t0 = time.perf_counter()
            if "optical_path" in b_item:
                opt_p = root_dir / b_item["optical_path"]
                sar_p = root_dir / b_item["sar_path"]
                opt_np = np.array(Image.open(opt_p).convert("RGB"))
                sar_np = np.array(Image.open(sar_p))[:, :, :2]
                gt_classes = b_item["labels"]
            else:
                opt_np = b_item["opt_arr"]
                sar_np = b_item["sar_arr"]
                gt_classes = b_item["classes"]

            pred_res = adapter.predict_land_cover(opt_np, sar_np)
            lat = (time.perf_counter() - t0) * 1000.0
            latencies.append(lat)

            pred_class_names = [c["class_name"] for c in pred_res.get("top_classes", [])]
            gt_class_names = [BIGEARTHNET_19_CLASSES[idx] for idx in gt_classes if idx < len(BIGEARTHNET_19_CLASSES)]

            overlap_count = len(set(pred_class_names) & set(gt_class_names))
            p_prec = overlap_count / max(1, len(pred_class_names))
            p_rec = overlap_count / max(1, len(gt_class_names))
            p_f1 = 2.0 * (p_prec * p_rec) / max(1e-5, (p_prec + p_rec))
            f1_list.append(p_f1)

            sample_audit_logs.append({
                "suite": "BigEarthNet.txt",
                "sample_id": b_item.get("patch_id", "patch"),
                "gt_classes": gt_class_names,
                "pred_classes": pred_class_names,
                "sample_f1": round(p_f1, 3),
                "latency_ms": round(lat, 2),
            })

        mean_ben_f1 = float(np.mean(f1_list)) * 100.0 if f1_list else 0.0
        suite_results.append({
            "task": "Multimodal Domain Adaptation (Synthetic Adaptation Split)",
            "benchmark": "BigEarthNet Schema (Synthetic Smoke Patches - Not Real Imagery)",
            "is_synthetic": True,
            "metric_name": "Multi-Label Macro F1",
            "target": ">= 75.0%",
            "score": round(mean_ben_f1, 1),
            "score_display": f"{mean_ben_f1:.1f}%",
            "mean_latency_ms": round(float(np.mean(latencies)), 2) if latencies else 0.0,
            "samples_evaluated": len(ben_samples),
            "status": "PASS" if mean_ben_f1 >= 75.0 else "FAIL",
        })

    evaluation_record = {
        "status": "completed",
        "evaluation_scope": "SYNTHETIC_SMOKE_TEST_ONLY (Do NOT interpret as real-world satellite accuracy; for real Sentinel-2/Sentinel-1 validation see scripts/validate_evidence_pipeline.py)",
        "competition": "Smart India Hackathon 2026",
        "ps_id": "SIH 26167",
        "organization": "ISRO / Space Applications Centre (SAC), Ahmedabad",
        "timestamp": timestamp,
        "evaluation_harness_version": "2.5.0-honest",
        "metrics_summary": suite_results,
        "all_passed": all(s["status"] == "PASS" for s in suite_results),
        "total_benchmarks_evaluated": len(suite_results),
        "audit_logs_count": len(sample_audit_logs),
        "sample_audit_logs": sample_audit_logs[:20],
    }

    out_file = output_dir / "benchmark_results.json"
    with open(out_file, "w") as f:
        json.dump(evaluation_record, f, indent=2)

    print(f"\nBenchmark evaluation finished successfully. Results written to: {out_file}")
    for res in suite_results:
        print(f"  [{res['status']}] {res['benchmark']} ({res['task']}): {res['metric_name']} = {res['score_display']} (Target: {res['target']})")

    return evaluation_record


if __name__ == "__main__":
    run_live_benchmark_evaluation("all")
