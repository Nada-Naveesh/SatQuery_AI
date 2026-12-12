"""
End-to-end verification for chronological bi-temporal ordering, OAuth + token refresh,
Sentinel Hub Process API multi-band GeoTIFF raster retrieval, spatial alignment,
BiTemporalChangeTool execution on loaded_pair_id, and PDF report generation.
"""

import io
import json
import urllib.error
from unittest.mock import patch
import numpy as np
import pytest
import tifffile
from starlette.testclient import TestClient

from backend.app.main import app
from backend.app.providers.copernicus_auth import copernicus_auth
from backend.app.providers.copernicus_provider import copernicus_provider

client = TestClient(app)


def _make_mock_process_tiff_bytes(width: int = 64, height: int = 64, add_urban_patch: bool = False) -> bytes:
    """Builds a real 5-band UINT16 TIFF matching Process API output [B02, B03, B04, B08, dataMask]."""
    arr = np.zeros((height, width, 5), dtype=np.uint16)
    arr[:, :, 0] = 600   # B02 Blue
    arr[:, :, 1] = 1100  # B03 Green
    arr[:, :, 2] = 800   # B04 Red
    arr[:, :, 3] = 3200  # B08 NIR (dense vegetation)
    arr[:, :, 4] = 1     # dataMask = valid
    if add_urban_patch:
        arr[12:44, 12:44, 0] = 1800
        arr[12:44, 12:44, 1] = 2000
        arr[12:44, 12:44, 2] = 2400
        arr[12:44, 12:44, 3] = 1900
    buf = io.BytesIO()
    tifffile.imwrite(buf, arr)
    return buf.getvalue()


def test_chronological_validation_rejects_reversed_dates():
    resp = client.post(
        "/api/v1/copernicus/load-pair",
        json={
            "t1_scene_id": "vja_s2_2026_09_02",
            "t1_date": "2026-09-02",
            "t2_scene_id": "vja_s2_2025_08_15",
            "t2_date": "2025-08-15",
            "bbox": [80.58, 16.45, 80.71, 16.57],
            "satellite": "sentinel-2",
            "aoi_name": "Vijayawada",
        },
    )
    assert resp.status_code == 400
    data = resp.json()
    assert data["ready_for_analysis"] is False
    assert "earlier" in data["error"].lower()


def test_missing_prearchive_dates_not_faked_with_thumbnails():
    # Pre-archive / impossible dates must never fall back to JPG thumbnails or 2025 Kankipadu PNGs
    with patch.dict(
        "os.environ",
        {"COPERNICUS_CLIENT_ID": "", "COPERNICUS_CLIENT_SECRET": "", "COPERNICUS_USERNAME": "", "COPERNICUS_PASSWORD": ""},
    ):
        copernicus_auth.client_id = ""
        copernicus_auth.client_secret = ""
        copernicus_auth.username = ""
        copernicus_auth.password = ""
        copernicus_auth.invalidate()
        resp = client.post(
            "/api/v1/copernicus/load-pair",
            json={
                "t1_scene_id": "S1A_IW_GRDH_1SDV_19990101_TEST",
                "t1_date": "1999-01-01",
                "t2_scene_id": "S1A_IW_GRDH_1SDV_19991231_TEST",
                "t2_date": "1999-12-31",
                "bbox": [80.58, 16.45, 80.71, 16.57],
                "satellite": "sentinel-1",
                "aoi_name": "Vijayawada, India",
            },
        )
    assert resp.status_code in (401, 502)
    data = resp.json()
    assert data["ready_for_analysis"] is False
    assert data["t1_status"]["loaded"] is False
    assert data["t2_status"]["loaded"] is False


def test_open_sentinel1_rtc_load_pair_2020_vs_2026_and_analyze():
    # User's exact Sentinel-1 dates (2020-11-14 vs 2026-12-08) load real VV/VH SAR COGs cleanly without .env credentials
    with patch.dict(
        "os.environ",
        {"COPERNICUS_CLIENT_ID": "", "COPERNICUS_CLIENT_SECRET": "", "COPERNICUS_USERNAME": "", "COPERNICUS_PASSWORD": ""},
    ):
        copernicus_auth.client_id = ""
        copernicus_auth.client_secret = ""
        copernicus_auth.username = ""
        copernicus_auth.password = ""
        copernicus_auth.invalidate()
        load_resp = client.post(
            "/api/v1/copernicus/load-pair",
            json={
                "t1_scene_id": "S1A_IW_GRDH_1SDV_20201114_OPEN",
                "t1_date": "2020-11-14",
                "t2_scene_id": "S1D_IW_GRDH_1SDV_20261208_OPEN",
                "t2_date": "2026-12-08",
                "bbox": [80.58, 16.45, 80.71, 16.57],
                "satellite": "sentinel-1",
                "aoi_name": "Vijayawada, India",
            },
        )
    assert load_resp.status_code == 200
    ldata = load_resp.json()
    assert ldata["ready_for_analysis"] is True
    assert ldata["bands"] == ["VV", "VH"] or len(ldata["bands"]) == 2
    assert ldata["t1_status"]["loaded"] is True
    assert ldata["t2_status"]["loaded"] is True

    analyze_resp = client.post(
        "/api/v1/analyze",
        data={
            "query": "Detect SAR radar backscatter changes between 2020 and 2026.",
            "input_mode": "bitemporal_pair",
            "loaded_pair_id": ldata["pair_id"],
        },
    )
    assert analyze_resp.status_code == 200
    adata = analyze_resp.json()
    assert adata["status"] == "success"
    assert adata["detected_task"] == "change_detection"
    assert adata["result"]["visual_evidence"]["overlay_base64"].startswith("data:image/png;base64,")


def test_open_sentinel2_cog_load_pair_2019_vs_2025_and_analyze():
    # Without ANY .env CDSE credentials, Sentinel-2 L2A 2019-11-27 vs 2025-12-30 retrieves real 4-band COGs
    with patch.dict(
        "os.environ",
        {"COPERNICUS_CLIENT_ID": "", "COPERNICUS_CLIENT_SECRET": "", "COPERNICUS_USERNAME": "", "COPERNICUS_PASSWORD": ""},
    ):
        copernicus_auth.client_id = ""
        copernicus_auth.client_secret = ""
        copernicus_auth.username = ""
        copernicus_auth.password = ""
        copernicus_auth.invalidate()
        load_resp = client.post(
            "/api/v1/copernicus/load-pair",
            json={
                "t1_scene_id": "S2A_MSIL2A_20191127T051121_44QMD_OPEN",
                "t1_date": "2019-11-27",
                "t2_scene_id": "S2B_MSIL2A_20251230T051219_44QMD_OPEN",
                "t2_date": "2025-12-30",
                "bbox": [80.58, 16.45, 80.71, 16.57],
                "satellite": "sentinel-2",
                "aoi_name": "Vijayawada, India",
            },
        )
    assert load_resp.status_code == 200
    ldata = load_resp.json()
    assert ldata["ready_for_analysis"] is True
    assert ldata["t1_date"] == "2019-11-27"
    assert ldata["t2_date"] == "2025-12-30"
    assert ldata["bands"] == ["B02", "B03", "B04", "B08"]
    assert "cog" in ldata["t1_status"]["source"] or "cache" in ldata["t1_status"]["source"]
    assert "cog" in ldata["t2_status"]["source"] or "cache" in ldata["t2_status"]["source"]

    analyze_resp = client.post(
        "/api/v1/analyze",
        data={
            "query": "What changed between 2019 and 2025 in Vijayawada?",
            "input_mode": "bitemporal_pair",
            "loaded_pair_id": ldata["pair_id"],
        },
    )
    assert analyze_resp.status_code == 200
    adata = analyze_resp.json()
    assert adata["status"] == "success"
    assert adata["detected_task"] == "change_detection"
    assert adata["result"]["visual_evidence"]["overlay_base64"].startswith("data:image/png;base64,")


def test_oauth_token_refresh_process_api_download_alignment_change_and_pdf():
    tiff_t1 = _make_mock_process_tiff_bytes(add_urban_patch=False)
    tiff_t2 = _make_mock_process_tiff_bytes(add_urban_patch=True)

    token_calls = {"count": 0}
    process_calls = {"count": 0}

    class _MockResp:
        def __init__(self, status: int, body: bytes):
            self.status = status
            self._body = body

        def read(self):
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=30.0):
        url = req.full_url
        if "openid-connect/token" in url:
            token_calls["count"] += 1
            tok = f"mock-cdse-token-{token_calls['count']}"
            return _MockResp(200, json.dumps({"access_token": tok, "expires_in": 600}).encode("utf-8"))
        if "/api/v1/process" in url:
            process_calls["count"] += 1
            auth_hdr = req.get_header("Authorization") or ""
            # Simulate expired token 401 on the very first Process API request to verify automatic refresh
            if process_calls["count"] == 1 and "token-1" in auth_hdr:
                raise urllib.error.HTTPError(url, 401, "Unauthorized", {}, io.BytesIO(b"token expired"))
            payload = json.loads(req.data.decode("utf-8"))
            tr = payload["input"]["data"][0]["dataFilter"]["timeRange"]["from"]
            return _MockResp(200, tiff_t1 if tr.startswith("2020") else tiff_t2)
        raise AssertionError(f"Unexpected URL in mock: {url}")

    from backend.app.providers.process_client import PROCESS_CACHE_DIR
    for old_mock in PROCESS_CACHE_DIR.glob("S2*_MOCK_*"):
        old_mock.unlink(missing_ok=True)

    with patch.dict("os.environ", {"COPERNICUS_CLIENT_ID": "test-id", "COPERNICUS_CLIENT_SECRET": "test-secret"}):
        copernicus_auth.invalidate()
        try:
            with patch("urllib.request.urlopen", side_effect=fake_urlopen):
                load_resp = client.post(
                    "/api/v1/copernicus/load-pair",
                    json={
                        "t1_scene_id": "S2A_MSIL2A_20201231_MOCK_T1",
                        "t1_date": "2020-12-31",
                        "t2_scene_id": "S2B_MSIL2A_20211231_MOCK_T2",
                        "t2_date": "2021-12-31",
                        "bbox": [80.58, 16.45, 80.71, 16.57],
                        "satellite": "sentinel-2",
                        "aoi_name": "Vijayawada, India",
                    },
                )
        finally:
            copernicus_auth.client_id = ""
            copernicus_auth.client_secret = ""
            copernicus_auth.invalidate()
            for old_mock in PROCESS_CACHE_DIR.glob("S2*_MOCK_*"):
                old_mock.unlink(missing_ok=True)

    assert load_resp.status_code == 200
    ldata = load_resp.json()
    assert ldata["ready_for_analysis"] is True
    assert ldata["t1_date"] == "2020-12-31"
    assert ldata["t2_date"] == "2021-12-31"
    assert ldata["bands"] == ["B02", "B03", "B04", "B08"]
    assert ldata["t1_status"]["loaded"] is True
    assert ldata["t2_status"]["loaded"] is True
    assert token_calls["count"] >= 2  # Verified automatic 401 refresh happened cleanly
    pair_id = ldata["pair_id"]

    # Check both preview URLs render valid PNGs from downloaded rasters
    p1 = client.get(ldata["t1_preview_url"])
    p2 = client.get(ldata["t2_preview_url"])
    assert p1.status_code == 200 and p1.headers["content-type"] == "image/png"
    assert p2.status_code == 200 and p2.headers["content-type"] == "image/png"

    # Run BiTemporalChangeTool via loaded_pair_id -> real B02/B03/B04/B08 raster change detection
    analyze_resp = client.post(
        "/api/v1/analyze",
        data={
            "query": "Quantify newly built-up structures and vegetation change between 2020 and 2021.",
            "input_mode": "bitemporal_pair",
            "loaded_pair_id": pair_id,
        },
    )
    assert analyze_resp.status_code == 200
    adata = analyze_resp.json()
    assert adata["status"] == "success"
    assert adata["detected_task"] == "change_detection"
    assert adata["input_summary"]["location_available"] is True
    assert adata["result"]["visual_evidence"]["overlay_base64"].startswith("data:image/png;base64,")
    assert adata["result"]["visual_evidence"]["metric_summary"]["total_changed_ha"] > 0.0

    # Verify PDF report generation on that actual multi-band analysis trace
    trace_id = adata["execution_trace"]["trace_id"]
    pdf_resp = client.get(f"/api/v1/report/pdf?trace_id={trace_id}")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert len(pdf_resp.content) > 2000


def test_verified_local_vijayawada_multiband_geotiff_load_pair_and_chronology():
    # Verify search_scenes chronological ordering on Vijayawada
    search_resp = client.get("/api/copernicus/scenes?aoi_name=Vijayawada&limit=4")
    assert search_resp.status_code == 200
    scenes = search_resp.json()["scenes"]
    if len(scenes) >= 2:
        dates = [s["date"] for s in scenes]
        assert dates == sorted(dates)

    # Load verified local Vijayawada 2025 vs 2026 multi_band.tif pair via /api/v1/copernicus/load-pair
    load_resp = client.post(
        "/api/v1/copernicus/load-pair",
        json={
            "t1_scene_id": "vja_s2_2025_08_15",
            "t1_date": "2025-08-15",
            "t2_scene_id": "vja_s2_2026_09_02",
            "t2_date": "2026-09-02",
            "bbox": [80.58, 16.45, 80.71, 16.57],
            "satellite": "sentinel-2",
            "aoi_name": "Vijayawada, India",
        },
    )
    assert load_resp.status_code == 200
    ldata = load_resp.json()
    assert ldata["ready_for_analysis"] is True
    assert ldata["t1_status"]["source"] == "verified_local_geotiff"
    assert ldata["t2_status"]["source"] == "verified_local_geotiff"
    assert ldata["bands"] == ["B02", "B03", "B04", "B08"]

    # Execute actual BiTemporalChangeTool on loaded 4-band pair
    analyze_resp = client.post(
        "/api/v1/analyze",
        data={
            "query": "What infrastructure and water changes occurred in Vijayawada?",
            "input_mode": "bitemporal_pair",
            "loaded_pair_id": ldata["pair_id"],
        },
    )
    assert analyze_resp.status_code == 200
    adata = analyze_resp.json()
    assert adata["detected_task"] == "change_detection"
    assert adata["result"]["visual_evidence"]["overlay_base64"].startswith("data:image/png;base64,")

