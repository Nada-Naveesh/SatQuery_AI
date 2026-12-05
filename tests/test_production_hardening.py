import io
import time
import uuid

import numpy as np
import pytest
import tifffile
from PIL import Image
from starlette.testclient import TestClient

from backend.app.main import (
    _crop_images_to_aoi_bbox,
    app,
    check_rate_limit,
)
from backend.app.services.db_service import db_service
from backend.app.services.trace_service import TraceService
from backend.app.tools.change_tool import BiTemporalChangeTool
from backend.app.tools.grounding_tool import TextGuidedGroundingTool
from backend.app.tools.report_tool import ReportGeneratorTool
from backend.app.utils.image_io import extract_raster_metadata, load_image_from_bytes

client = TestClient(app)


def _make_png_bytes(width: int = 64, height: int = 64, rgb: tuple = (40, 140, 60)) -> bytes:
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    arr[:, :] = rgb
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


def test_security_headers_present():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


def test_blank_query_returns_400():
    img_bytes = _make_png_bytes()
    resp = client.post(
        "/api/v1/analyze",
        data={"query": "   ", "input_mode": "single_optical"},
        files=[("files", ("sample.png", img_bytes, "image/png"))],
    )
    assert resp.status_code == 400


def test_empty_and_corrupt_uploads_rejected():
    resp_empty = client.post(
        "/api/v1/analyze",
        data={"query": "Describe landscape", "input_mode": "single_optical"},
        files=[("files", ("empty.png", b"", "image/png"))],
    )
    assert resp_empty.status_code == 400

    resp_corrupt = client.post(
        "/api/v1/analyze",
        data={"query": "Describe landscape", "input_mode": "single_optical"},
        files=[("files", ("corrupt.png", b"not-a-valid-png-payload", "image/png"))],
    )
    assert resp_corrupt.status_code == 400


def test_path_traversal_blocked_across_endpoints():
    with pytest.raises(ValueError):
        TraceService.validate_trace_id("../secret")
    with pytest.raises(ValueError):
        TraceService.validate_trace_id("foo/bar")

    for bad_id in ["..%2F..%2Fetc", "invalid$trace!"]:
        assert client.get(f"/api/v1/traces/{bad_id}").status_code in (400, 404)
        assert client.get(f"/api/traces/{bad_id}").status_code in (400, 404)
        assert client.get(f"/api/analysis/{bad_id}").status_code in (400, 404)

    pdf_resp = client.get("/api/v1/report/pdf", params={"trace_id": "../../etc/passwd"})
    assert pdf_resp.status_code == 400


def test_rate_limiter_sliding_window():
    key = f"test-client-{uuid.uuid4().hex[:8]}"
    assert check_rate_limit(key, limit_per_min=3) is True
    assert check_rate_limit(key, limit_per_min=3) is True
    assert check_rate_limit(key, limit_per_min=3) is True
    assert check_rate_limit(key, limit_per_min=3) is False


def test_aoi_bbox_cropping_and_endpoint():
    arr = np.zeros((100, 100, 3), dtype=np.uint8)
    cropped = _crop_images_to_aoi_bbox([arr], "[0.1, 0.2, 0.6, 0.8]")
    assert len(cropped) == 1
    assert cropped[0].shape == (60, 50, 3)

    # Degenerate or invalid bbox should safely leave imagery unchanged
    unchanged = _crop_images_to_aoi_bbox([arr], "not-json")
    assert unchanged[0].shape == (100, 100, 3)

    img1 = _make_png_bytes(128, 128, (30, 150, 50))
    img2 = _make_png_bytes(128, 128, (200, 80, 70))
    resp = client.post(
        "/api/v1/analyze",
        data={
            "query": "What changed inside this selected region?",
            "input_mode": "bi_temporal_pair",
            "aoi_bbox": "[0.1, 0.1, 0.6, 0.6]",
        },
        files=[
            ("files", ("t1.png", img1, "image/png")),
            ("files", ("t2.png", img2, "image/png")),
        ],
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["detected_task"] == "change_detection"
    assert payload["input_summary"]["dimensions"] == [64, 64, 3]


def test_single_channel_tiff_and_metadata_extraction():
    gray = np.full((64, 64), 120, dtype=np.uint8)
    buf = io.BytesIO()
    tifffile.imwrite(buf, gray)
    raw = buf.getvalue()

    loaded, fmt = load_image_from_bytes(raw, "mono.tif")
    assert fmt == "TIFF"
    assert loaded.shape == (64, 64, 3)

    meta_unreferenced = extract_raster_metadata(raw, "mono.tif")
    assert meta_unreferenced["is_georeferenced"] is False

    # GeoTIFF with ModelPixelScaleTag (33550) should detect georeferencing
    geo_buf = io.BytesIO()
    tifffile.imwrite(
        geo_buf,
        gray,
        extratags=[(33550, "d", 3, (10.0, 10.0, 0.0), False)],
    )
    meta_geotiff = extract_raster_metadata(geo_buf.getvalue(), "georef.tif")
    assert meta_geotiff["is_georeferenced"] is True
    assert meta_geotiff["resolution_m"] == 10.0


def test_async_analysis_start_with_uploaded_files():
    t1 = _make_png_bytes(96, 96, (30, 130, 60))
    t2 = _make_png_bytes(96, 96, (210, 75, 70))
    start_resp = client.post(
        "/api/analysis/start",
        data={"query": "Detect new built-up infrastructure changes", "input_mode": "bi_temporal_pair"},
        files=[
            ("files", ("before.png", t1, "image/png")),
            ("files", ("after.png", t2, "image/png")),
        ],
    )
    assert start_resp.status_code == 200
    job_id = start_resp.json()["job_id"]

    status_data = None
    for _ in range(40):
        status_resp = client.get(f"/api/analysis/{job_id}")
        assert status_resp.status_code == 200
        status_data = status_resp.json()
        if status_data["status"] in ("completed", "failed"):
            break
        time.sleep(0.05)

    assert status_data is not None
    assert status_data["status"] == "completed"

    res_resp = client.get(f"/api/analysis/{job_id}/results")
    assert res_resp.status_code == 200
    res_json = res_resp.json()
    assert res_json["trace_id"].startswith("trace-")
    assert "detected_task" in res_json


def test_sqlite_db_persistence_for_traces_and_jobs():
    tid = f"trace-db-test-{uuid.uuid4().hex[:8]}"
    now = time.time()
    db_service.save_trace(
        tid,
        {
            "trace_id": tid,
            "detected_task": "vqa",
            "total_execution_time_ms": 12.5,
            "integrity_hash": "abc123",
            "tools_executed": [{"tool_name": "rs_vqa_tool"}],
            "input_configuration": "64x64 RGB",
        },
        created_at=now,
    )
    fetched = db_service.get_trace(tid)
    assert fetched is not None
    assert fetched["trace_id"] == tid
    assert any(item["trace_id"] == tid for item in db_service.list_traces(limit=25))

    jid = f"job-db-test-{uuid.uuid4().hex[:8]}"
    db_service.upsert_job(
        job_id=jid,
        status="completed",
        stage="done",
        progress_pct=100,
        message="Finished",
        error=None,
        result={"ok": True},
        created_at=now,
        updated_at=now,
    )
    fetched_job = db_service.get_job(jid)
    assert fetched_job is not None
    assert fetched_job["status"] == "completed"
    assert fetched_job["result"] == {"ok": True}


def test_detected_regions_and_report_tool():
    t1 = np.full((128, 128, 3), 40, dtype=np.uint8)
    t1[:, :, 1] = 160
    t2 = t1.copy()
    t2[20:70, 30:80] = [220, 80, 70]  # Clear built-up patch

    change_res = BiTemporalChangeTool().run(
        [t1, t2],
        query="What changed between T1 and T2?",
        parameters={"resolution_m": 10.0},
    )
    regions = change_res.metric_summary.get("detected_regions", [])
    assert isinstance(regions, list)
    assert len(regions) >= 1
    assert 0.0 <= regions[0]["ymin_norm"] < regions[0]["ymax_norm"] <= 1.0
    assert 0.0 <= regions[0]["xmin_norm"] < regions[0]["xmax_norm"] <= 1.0

    ground_res = TextGuidedGroundingTool().run([t2], query="Locate buildings and bright features")
    assert isinstance(ground_res.metric_summary.get("detected_regions"), list)

    report_res = ReportGeneratorTool().run(
        images=[t1, t2],
        query="Generate mission dossier & verify <urban> changes",
        parameters={"trace_id": f"trace-rpt-{uuid.uuid4().hex[:6]}", "detected_task": "change_detection"},
    )
    assert report_res.parameters.get("pdf_size_bytes", 0) > 500
    assert report_res.metric_summary.get("is_compiled") == 1.0
    assert "download_url" in report_res.parameters


def test_place_aliases_and_no_typo_fallback_to_vijayawada():
    for alias in ("vijag", "vizag", "Visakhapatnam"):
        resp = client.get(f"/api/aoi/search?q={alias}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["aoi"] == "visakhapatnam"
        assert abs(data["center"]["lat"] - 17.69) < 0.05
        assert abs(data["center"]["lon"] - 83.22) < 0.05

        scenes_resp = client.get(f"/api/copernicus/scenes?aoi_name={alias}&limit=2")
        assert scenes_resp.status_code == 200
        scenes_json = scenes_resp.json()
        assert abs(scenes_json["latitude"] - 17.69) < 0.05
        assert abs(scenes_json["longitude"] - 83.22) < 0.05

