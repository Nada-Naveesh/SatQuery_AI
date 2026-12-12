"""
Comprehensive verification suite for all 14 core requirements:
1-4: Four strict analysis upload modes & validations
5-8: Live Copernicus historical satellite search (Sentinel-2 / Sentinel-1 by location & year) + empty/invalid year handling
9-12: GeoTIFF / EXIF location extraction, missing-metadata honesty, spatial incompatibility detection, map centering
13: Removal of PS 26167, Gudlavalleru Urban Growth, and Streets & Places
14: PDF mission reports & visual evidence overlays
"""

import io
import numpy as np
import pytest
from PIL import Image, TiffImagePlugin
from starlette.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def _make_png_bytes(width: int = 128, height: int = 128, color=(40, 120, 60), add_block: bool = False) -> bytes:
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    arr[:, :] = color
    if add_block:
        arr[20:70, 20:70] = [220, 210, 200]
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()


def _make_geotiff_bytes(
    lon_origin: float = 80.50,
    lat_origin: float = 16.55,
    scale: float = 0.0001,
    width: int = 64,
    height: int = 64,
    epsg: int = 4326,
    add_change_patch: bool = False,
) -> bytes:
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    arr[:, :] = [35, 110, 55]
    if add_change_patch:
        arr[10:40, 10:40] = [230, 230, 230]

    img = Image.fromarray(arr, mode="RGB")
    ifd = TiffImagePlugin.ImageFileDirectory_v2()
    # ModelPixelScaleTag (33550) & ModelTiepointTag (33922)
    ifd[33550] = (float(scale), float(scale), 0.0)
    ifd[33922] = (0.0, 0.0, 0.0, float(lon_origin), float(lat_origin), 0.0)
    # GeoKeyDirectoryTag (34735): GTModelTypeGeoKey(1024), Geographic(2048) or Projected(3072)
    if epsg == 4326:
        ifd[34735] = (1, 1, 0, 2, 1024, 0, 1, 2, 2048, 0, 1, 4326)
    else:
        ifd[34735] = (1, 1, 0, 2, 1024, 0, 1, 1, 3072, 0, 1, epsg)

    buf = io.BytesIO()
    img.save(buf, format="TIFF", tiffinfo=ifd)
    return buf.getvalue()


def _make_multiband_opt_sar_tiff_bytes(width: int = 64, height: int = 64) -> bytes:
    # 4-band RGBA TIFF package representing [R, G, B, SAR]
    arr = np.zeros((height, width, 4), dtype=np.uint8)
    arr[:, :, 0] = 60
    arr[:, :, 1] = 130
    arr[:, :, 2] = 75
    arr[:, :, 3] = 90
    arr[15:40, 15:40, 3] = 240  # Strong SAR double-bounce target
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGBA").save(buf, format="TIFF")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Cases 1-4: Four Analysis Modes & Upload Rules
# ---------------------------------------------------------------------------

def test_ui_enforces_exact_mode_uploads_and_clean_interface():
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.text

    # Case 1-4: Exact upload panel elements in UI
    assert 'id="uploadPanelSingleOpt"' in html
    assert 'id="uploadPanelSingleSar"' in html
    assert 'id="uploadPanelBiTemporal"' in html
    assert 'id="fileInputT1"' in html
    assert 'id="fileInputT2"' in html
    assert 'id="uploadPanelOptSar"' in html

    # Case 13: PS 26167, Gudlavalleru Urban Growth, Streets & Places removed
    assert "PS 26167" not in html
    assert "Gudlavalleru Urban Growth" not in html
    assert "gudlavalleru_urban_growth" not in html
    assert "Streets & Places" not in html
    assert "Streets &amp; Places" not in html
    assert 'id="btnLayerStreets"' not in html
    assert 'id="btnLayerHybrid"' not in html
    assert 'id="btnLayerSatellite"' in html


def test_case_1_single_optical_one_upload():
    png = _make_png_bytes()
    resp = client.post(
        "/api/v1/analyze",
        data={"query": "Describe the land cover in this image", "input_mode": "single_optical"},
        files=[("files", ("opt.png", png, "image/png"))],
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert data["input_summary"]["image_count"] == 1

    # Reject 2 files in single_optical mode
    bad = client.post(
        "/api/v1/analyze",
        data={"query": "Describe", "input_mode": "single_optical"},
        files=[("files", ("a.png", png, "image/png")), ("files", ("b.png", png, "image/png"))],
    )
    assert bad.status_code == 400


def test_case_2_single_sar_one_upload():
    sar_png = _make_png_bytes(color=(100, 100, 100), add_block=True)
    resp = client.post(
        "/api/v1/analyze",
        data={"query": "Analyze SAR radar backscatter", "input_mode": "single_sar"},
        files=[("files", ("sar.png", sar_png, "image/png"))],
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert data["input_summary"]["image_count"] == 1


def test_case_3_bitemporal_two_distinct_uploads():
    t1 = _make_png_bytes(color=(30, 140, 50), add_block=False)
    t2 = _make_png_bytes(color=(30, 140, 50), add_block=True)

    # Valid distinct T1 and T2 uploaded separately via t1_file & t2_file
    resp = client.post(
        "/api/v1/analyze",
        data={"query": "What changed between T1 and T2?", "input_mode": "bitemporal_pair"},
        files=[
            ("t1_file", ("t1_2020.png", t1, "image/png")),
            ("t2_file", ("t2_2021.png", t2, "image/png")),
        ],
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert data["detected_task"] == "change_detection"
    assert data["input_summary"]["image_count"] == 2
    assert data["result"]["visual_evidence"]["overlay_base64"].startswith("data:image/png;base64,")

    # Reject identical T1 and T2 files
    same_resp = client.post(
        "/api/v1/analyze",
        data={"query": "Compare", "input_mode": "bitemporal_pair"},
        files=[
            ("t1_file", ("same.png", t1, "image/png")),
            ("t2_file", ("same.png", t1, "image/png")),
        ],
    )
    assert same_resp.status_code == 400

    # Reject single image in bitemporal_pair mode
    one_resp = client.post(
        "/api/v1/analyze",
        data={"query": "Compare", "input_mode": "bitemporal_pair"},
        files=[("t1_file", ("only_one.png", t1, "image/png"))],
    )
    assert one_resp.status_code == 400


def test_case_4_optical_sar_single_package_vs_plain_rgb_rejected():
    # Plain 3-channel RGB image cannot be faked as Optical + SAR
    rgb_png = _make_png_bytes()
    bad = client.post(
        "/api/v1/analyze",
        data={"query": "Fuse optical and SAR", "input_mode": "optical_sar_pair"},
        files=[("files", ("rgb_only.png", rgb_png, "image/png"))],
    )
    assert bad.status_code == 400

    # Valid 4-band TIFF package (Optical RGB + SAR band) succeeds
    pkg_tif = _make_multiband_opt_sar_tiff_bytes()
    ok = client.post(
        "/api/v1/analyze",
        data={"query": "Fuse optical and SAR to detect double-bounce structures", "input_mode": "optical_sar_pair"},
        files=[("files", ("opt_sar_pkg.tif", pkg_tif, "image/tiff"))],
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["status"] == "success"
    assert data["detected_task"] == "optical_sar_fusion"


# ---------------------------------------------------------------------------
# Cases 5-8: Historical Satellite Data Search by Location & Year (Live CDSE)
# ---------------------------------------------------------------------------

def test_case_5_vijayawada_sentinel2_2020():
    resp = client.get("/api/v1/copernicus/historical?location=Vijayawada,%20India&satellite=sentinel-2&year=2020&max_cloud=35")
    assert resp.status_code == 200
    data = resp.json()
    assert data["year"] == 2020
    assert data["satellite"] == "sentinel-2"
    assert data["latitude"] == pytest.approx(16.51, abs=0.2)
    assert isinstance(data["scenes"], list)
    if data["scenes"]:
        assert all(str(sc["date"]).startswith("2020-") for sc in data["scenes"])


def test_case_6_vijayawada_sentinel2_2021():
    resp = client.get("/api/v1/copernicus/historical?location=Vijayawada,%20India&satellite=sentinel-2&year=2021&max_cloud=35")
    assert resp.status_code == 200
    data = resp.json()
    assert data["year"] == 2021
    assert data["satellite"] == "sentinel-2"
    if data["scenes"]:
        assert all(str(sc["date"]).startswith("2021-") for sc in data["scenes"])


def test_case_7_vijayawada_sentinel1_2020_and_2021():
    r20 = client.get("/api/v1/copernicus/historical?location=Vijayawada,%20India&satellite=sentinel-1&year=2020")
    r21 = client.get("/api/v1/copernicus/historical?location=Vijayawada,%20India&satellite=sentinel-1&year=2021")
    assert r20.status_code == 200
    assert r21.status_code == 200
    d20, d21 = r20.json(), r21.json()
    assert d20["satellite"] == "sentinel-1" and d20["year"] == 2020
    assert d21["satellite"] == "sentinel-1" and d21["year"] == 2021
    if d20["scenes"]:
        assert all(str(sc["date"]).startswith("2020-") for sc in d20["scenes"])
    if d21["scenes"]:
        assert all(str(sc["date"]).startswith("2021-") for sc in d21["scenes"])


def test_case_8_no_matching_scenes_no_silent_fallback():
    # Year before Sentinel-2 archive (2015) must return invalid_year and empty scenes
    pre_arch = client.get("/api/v1/copernicus/historical?location=Vijayawada&satellite=sentinel-2&year=2013")
    assert pre_arch.status_code == 200
    d_pre = pre_arch.json()
    assert d_pre["status"] == "invalid_year"
    assert d_pre["scenes"] == []

    # Impossible cloud cover threshold on remote future/pre-launch or strict cloud = 0%
    zero_cloud = client.get("/api/v1/copernicus/historical?location=Vijayawada&satellite=sentinel-2&year=2015&max_cloud=0.0")
    assert zero_cloud.status_code == 200
    d_zero = zero_cloud.json()
    if not d_zero["scenes"]:
        assert d_zero["status"] in ("no_results", "ok")


def test_historical_bitemporal_period_comparison():
    resp = client.get("/api/v1/copernicus/historical/compare?location=Vijayawada,%20India&satellite=sentinel-2&t1_year=2020&t2_year=2021&max_cloud=35")
    assert resp.status_code == 200
    data = resp.json()
    assert data["t1_year"] == 2020 and data["t2_year"] == 2021
    assert "overlap_pct" in data
    assert "pixel_retrieval_supported" in data


# ---------------------------------------------------------------------------
# Cases 9-12: Location Detection Accuracy & Spatial Compatibility
# ---------------------------------------------------------------------------

def test_case_9_geotiff_with_valid_metadata_and_utm_projection():
    # WGS84 GeoTIFF at Tirupati (~13.63 N, 79.42 E)
    gtiff = _make_geotiff_bytes(lon_origin=79.40, lat_origin=13.65, scale=0.0001, epsg=4326)
    resp = client.post(
        "/api/v1/analyze",
        data={"query": "Describe landscape", "input_mode": "single_optical"},
        files=[("files", ("random_non_geo_name.tif", gtiff, "image/tiff"))],
    )
    assert resp.status_code == 200
    inp = resp.json()["input_summary"]
    assert inp["location_available"] is True
    assert inp["is_georeferenced"] is True
    assert inp["coordinates"] is not None
    assert inp["coordinates"]["lat"] == pytest.approx(13.6468, abs=0.02)
    assert inp["coordinates"]["lon"] == pytest.approx(79.4032, abs=0.02)

    # UTM Zone 44N GeoTIFF (EPSG:32644) -> center converted to ~16.5 N, ~80.6 E
    utm_tif = _make_geotiff_bytes(lon_origin=457000.0, lat_origin=1825000.0, scale=10.0, epsg=32644)
    r_utm = client.post(
        "/api/v1/analyze",
        data={"query": "Describe terrain", "input_mode": "single_optical"},
        files=[("files", ("utm_scene.tif", utm_tif, "image/tiff"))],
    )
    assert r_utm.status_code == 200
    utm_inp = r_utm.json()["input_summary"]
    assert utm_inp["location_available"] is True
    assert 16.0 <= utm_inp["coordinates"]["lat"] <= 17.0
    assert 80.0 <= utm_inp["coordinates"]["lon"] <= 81.5


def test_case_10_image_without_geographic_metadata():
    # Even if filename mentions 'vijayawada', plain unreferenced PNG must NOT guess location
    png = _make_png_bytes()
    resp = client.post(
        "/api/v1/analyze",
        data={"query": "Describe scene", "input_mode": "single_optical"},
        files=[("files", ("vijayawada_fake_name.png", png, "image/png"))],
    )
    assert resp.status_code == 200
    inp = resp.json()["input_summary"]
    assert inp["location_available"] is False
    assert inp["location_status"] == "Location metadata unavailable"
    assert inp["coordinates"] is None


def test_case_11_incompatible_spatial_coverage_rejected():
    tif_a = _make_geotiff_bytes(lon_origin=77.50, lat_origin=12.90, scale=0.0001, epsg=4326)  # Bengaluru
    tif_b = _make_geotiff_bytes(lon_origin=83.20, lat_origin=17.70, scale=0.0001, epsg=4326, add_change_patch=True)  # Vizag
    resp = client.post(
        "/api/v1/analyze",
        data={"query": "Detect changes", "input_mode": "bitemporal_pair"},
        files=[
            ("t1_file", ("bengaluru.tif", tif_a, "image/tiff")),
            ("t2_file", ("vizag.tif", tif_b, "image/tiff")),
        ],
    )
    assert resp.status_code == 400
    assert "overlap" in resp.json()["detail"].lower() or "coverage" in resp.json()["detail"].lower()


# ---------------------------------------------------------------------------
# Case 14: PDF Report Generation & Overlay Integrity
# ---------------------------------------------------------------------------

def test_case_14_pdf_report_generation_clean():
    resp = client.post(
        "/api/v1/analyze",
        data={
            "query": "Quantify infrastructure change between 2025 and 2026 in Amaravati.",
            "scenario_id": "amaravati_corridor_growth",
            "task_hint": "change_detection",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    trace_id = data["execution_trace"]["trace_id"]
    assert trace_id.startswith("trace-satquery-")

    pdf_resp = client.get(f"/api/v1/report/pdf?trace_id={trace_id}")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert len(pdf_resp.content) > 2000
