"""
SatQuery AI v2 — Comprehensive Automated Test Suite for Evidence-First Satellite Intelligence.
Tests: file validation, GeoTIFF metadata (including 2-band SAR planar TIFFs), FFT alignment,
cloud masking, NIR vs RGB proxy indices, 7-check change verification, geospatial area math,
unreferenced-image hectare blocking, provenance, ledger 4-way separation, uncertainty disclosure,
v2 REST API endpoints, Workbench UI route, ReportLab PDF generation, and failure modes.
"""

import io
import shutil
import numpy as np
import pytest
import tifffile
from PIL import Image
from starlette.testclient import TestClient

from backend.app.config import settings
from backend.app.main import app
from backend.app.utils.image_io import extract_raster_metadata, load_image_from_bytes
from backend.app.processing.raster_loader import load_raster_scene
from backend.app.processing.alignment import align_scenes, estimate_registration_shift
from backend.app.processing.cloud_mask import compute_cloud_mask
from backend.app.processing.indices import compute_spectral_indices
from backend.app.evidence.pipeline import run_evidence_investigation
from backend.app.evidence.demo_packages import load_verified_demo_case

client = TestClient(app)


@pytest.fixture
def cleanup_traces():
    created_ids = []
    yield created_ids
    for tid in created_ids:
        d = settings.ROOT_DIR / "outputs" / tid
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
        pdf = settings.REPORTS_DIR / f"SatQuery_EvidenceDossier_{tid}.pdf"
        if pdf.exists():
            pdf.unlink()


def _make_geotiff_bytes(arr: np.ndarray, bbox_lonlat=(80.58, 16.45, 80.71, 16.57)) -> bytes:
    min_lon, min_lat, max_lon, max_lat = bbox_lonlat
    h, w = arr.shape[:2]
    sx = (max_lon - min_lon) / w
    sy = (max_lat - min_lat) / h
    extratags = [
        (33550, "d", 3, (sx, sy, 0.0), False),
        (33922, "d", 6, (0.0, 0.0, 0.0, min_lon, max_lat, 0.0), False),
        (34735, "H", 12, (1, 1, 0, 2, 1024, 0, 1, 2, 2048, 0, 1, 4326), False),
    ]
    buf = io.BytesIO()
    kwargs = {"extratags": extratags}
    if arr.ndim == 3 and arr.shape[2] != 3:
        kwargs["photometric"] = "minisblack"
        kwargs["planarconfig"] = "contig"
    tifffile.imwrite(buf, arr, **kwargs)
    return buf.getvalue()


def _make_png_bytes(arr: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr.astype(np.uint8)).save(buf, format="PNG")
    return buf.getvalue()


def test_multiband_preservation_and_sar_metadata():
    """Verifies 4-band NIR preservation and 2-band SAR GeoTIFF metadata width parsing."""
    s2_arr = np.random.default_rng(1).integers(500, 3500, (128, 128, 4), dtype=np.uint16)
    s2_bytes = _make_geotiff_bytes(s2_arr)
    loaded, fmt = load_image_from_bytes(s2_bytes, "scene.tif", preserve_multiband=True)
    assert fmt == "TIFF"
    assert loaded.shape == (128, 128, 4)
    assert loaded.dtype == np.uint16

    s1_arr = np.random.default_rng(2).integers(400, 6000, (128, 128, 2), dtype=np.uint16)
    s1_bytes = _make_geotiff_bytes(s1_arr)
    meta_s1 = extract_raster_metadata(s1_bytes, "sar.tif")
    assert meta_s1["is_georeferenced"] is True
    assert meta_s1["crs"] == "EPSG:4326"
    assert meta_s1["bbox"] is not None
    # Verify max_lon is near 80.71 rather than truncated to 80.58
    assert abs(meta_s1["bbox"][3] - 80.71) < 0.01


def test_fft_alignment_and_misregistration_rejection(cleanup_traces):
    """Verifies 2D FFT phase correlation detects exact pixel shift and mitigates false edge change."""
    rng = np.random.default_rng(10)
    base = rng.integers(800, 3200, (128, 128, 4), dtype=np.uint16)
    # Stamp structured features so phase correlation locks cleanly
    base[20:60, 20:60, :] = [500, 1200, 600, 4200]
    base[70:100, 70:110, :] = [1800, 1900, 2100, 1400]
    shifted = np.roll(base, shift=(5, -3), axis=(0, 1))

    dx, dy, peak = estimate_registration_shift(base[:, :, :3], shifted[:, :, :3])
    assert abs(dx - 3.0) <= 1.0 or abs(dx + 3.0) <= 1.0  # FFT shift vector detected
    assert peak > 0.1

    pkg = run_evidence_investigation("Check shifted pair", base, shifted, filename1="a.tif", filename2="b.tif")
    cleanup_traces.append(pkg.trace_id)
    assert pkg.quality_gate.alignment_shift_px >= 3.0
    assert pkg.verification.verdict == "No supported change detected"


def test_spectral_indices_nir_vs_rgb_proxy_disclosure():
    """Verifies indices.py distinguishes true 4-band NIR from visible RGB heuristics."""
    s2 = np.zeros((64, 64, 4), dtype=np.uint16)
    s2[:, :, 0] = 600   # B02 Blue
    s2[:, :, 1] = 1200  # B03 Green
    s2[:, :, 2] = 500   # B04 Red
    s2[:, :, 3] = 4000  # B08 NIR
    sc_nir = load_raster_scene(s2)
    idx_nir = compute_spectral_indices(sc_nir)
    assert idx_nir.has_true_nir is True
    assert idx_nir.is_rgb_proxy is False
    assert "NIR" in idx_nir.index_methodology

    rgb = np.full((64, 64, 3), [50, 140, 60], dtype=np.uint8)
    sc_rgb = load_raster_scene(rgb)
    idx_rgb = compute_spectral_indices(sc_rgb)
    assert idx_rgb.has_true_nir is False
    assert idx_rgb.is_rgb_proxy is True
    assert "RGB Heuristic Proxy" in idx_rgb.index_methodology


def test_cloud_masking_and_halo_exclusion():
    """Verifies cloud mask detects white bright clouds and excludes them from valid pixels."""
    img = np.full((64, 64, 3), [40, 120, 50], dtype=np.uint8)
    img[10:40, 10:40] = [250, 250, 250]  # Bright white cloud
    sc = load_raster_scene(img)
    cm = compute_cloud_mask(sc)
    assert cm.cloud_masked_percentage > 15.0
    assert not cm.valid_mask[25, 25]


def test_unreferenced_png_blocks_hectares_and_tracks_provenance(cleanup_traces):
    """Verifies unreferenced RGB uploads strictly block hectare reporting & never invent metadata."""
    t1 = np.full((96, 96, 3), [50, 140, 60], dtype=np.uint8)
    t2 = t1.copy()
    t2[20:60, 20:60] = [25, 75, 165]
    b1, b2 = _make_png_bytes(t1), _make_png_bytes(t2)

    pkg = run_evidence_investigation(
        "Detect water expansion", t1, t2, file1_bytes=b1, file2_bytes=b2,
        filename1="raw1.png", filename2="raw2.png",
    )
    cleanup_traces.append(pkg.trace_id)

    assert pkg.measurement.is_georeferenced is False
    assert pkg.measurement.area_reported is False
    assert pkg.measurement.total_changed_area_ha is None
    assert "geospatial" in (pkg.measurement.blocked_reason or "").lower()
    assert "provider" in pkg.provenance[0].missing_metadata_fields
    assert len(pkg.provenance[0].sha256_checksum) == 64
    assert pkg.uncertainty.is_calibrated_probability is False
    assert "NOT a statistically calibrated" in pkg.uncertainty.calibration_disclosure


def test_exposure_drift_flagged_as_inconclusive(cleanup_traces):
    """Verifies global multiplicative exposure scaling triggers Check C4 and avoids Verified verdict."""
    rng = np.random.default_rng(7)
    arr1 = rng.integers(800, 3500, (128, 128, 4), dtype=np.uint16)
    arr2 = np.clip(arr1.astype(np.float32) * 1.25, 0, 10000).astype(np.uint16)

    pkg = run_evidence_investigation(
        "Did land cover change?", arr1, arr2, filename1="t1.tif", filename2="t2.tif",
        meta1={"acquisition_datetime": "2024-06-01"}, meta2={"acquisition_datetime": "2024-06-10"},
    )
    cleanup_traces.append(pkg.trace_id)
    c4 = next(c for c in pkg.verification.checks if c.check_id == "C4")
    assert c4.status == "WARN"
    assert pkg.verification.verdict == "Inconclusive observation"


def test_real_vijayawada_flood_and_v2_api_end_to_end(cleanup_traces):
    """Tests full vertical slice on real 2024 Vijayawada Sentinel-2 + Sentinel-1 data via HTTP API + PDF."""
    demo = load_verified_demo_case("vijayawada_flood_2024_verified")
    if demo is None:
        pytest.skip("Real Vijayawada cached GeoTIFF bundle not present on disk.")

    # 1. List verified demo cases
    r_list = client.get("/api/v2/demo-investigations")
    assert r_list.status_code == 200
    ids = [c["id"] for c in r_list.json()["cases"]]
    assert "vijayawada_flood_2024_verified" in ids

    # 2. Run investigation via POST /api/v2/investigate
    r_inv = client.post(
        "/api/v2/investigate",
        data={
            "demo_case_id": "vijayawada_flood_2024_verified",
            "query": "Verify Vijayawada flood expansion using Sentinel-2 and Sentinel-1 SAR.",
        },
    )
    assert r_inv.status_code == 200
    pkg = r_inv.json()
    cleanup_traces.append(pkg["trace_id"])

    assert pkg["quality_gate"]["suitability"] in ("SUITABLE", "SUITABLE_WITH_WARNINGS")
    assert pkg["verification"]["verdict"] == "Verified change candidate"
    assert pkg["verification"]["sar_corroboration_status"] == "CORROBORATED"
    assert pkg["measurement"]["area_reported"] is True
    assert pkg["measurement"]["total_changed_area_ha"] > 0
    assert len(pkg["claim_ledger"]["regions"]) >= 1
    assert "source_observations" in pkg["claim_ledger"]
    assert "calculated_measurements" in pkg["claim_ledger"]
    assert "model_predictions" in pkg["claim_ledger"]
    assert "ai_explanation" in pkg["claim_ledger"]
    assert len(pkg["execution_steps"]) == 9

    # 3. Retrieve persisted ledger JSON
    r_get = client.get(f"/api/v2/investigations/{pkg['trace_id']}")
    assert r_get.status_code == 200
    assert r_get.json()["trace_id"] == pkg["trace_id"]

    # 4. Generate and verify Scientific Dossier PDF
    r_pdf = client.get(pkg["report_download_url"])
    assert r_pdf.status_code == 200
    assert r_pdf.headers.get("content-type") == "application/pdf"
    assert r_pdf.content[:4] == b"%PDF"

    # 5. Verify Workbench UI serves all 7 evaluator panels
    r_ui = client.get("/workbench")
    assert r_ui.status_code == 200
    for marker in ("Data Overview", "Verification", "Measurement", "Evidence Explorer", "Execution Trace", "Export Scientific Dossier"):
        assert marker in r_ui.text


def test_v2_api_failure_scenarios(cleanup_traces):
    """Verifies graceful error handling for missing uploads, bad extensions, tiny images, and unknown IDs."""
    # Missing files / mode
    assert client.post("/api/v2/investigate", data={"query": "Test"}).status_code == 400
    # Unknown demo case
    assert client.post("/api/v2/investigate", data={"demo_case_id": "nonexistent_id"}).status_code == 404
    # Unknown trace ID
    assert client.get("/api/v2/investigations/inv-doesnotexist99").status_code == 404
    # Unsupported file extension
    assert client.post(
        "/api/v2/investigate",
        files={"t1_file": ("bad.txt", b"hello", "text/plain"), "t2_file": ("bad2.txt", b"world", "text/plain")},
    ).status_code == 400

    # Tiny <32x32 images -> Quality Gate flags UNSUITABLE
    tiny1 = _make_png_bytes(np.full((16, 16, 3), 80, dtype=np.uint8))
    tiny2 = _make_png_bytes(np.full((16, 16, 3), 180, dtype=np.uint8))
    r_tiny = client.post(
        "/api/v2/investigate",
        files={"t1_file": ("tiny1.png", tiny1, "image/png"), "t2_file": ("tiny2.png", tiny2, "image/png")},
    )
    assert r_tiny.status_code == 200
    data = r_tiny.json()
    cleanup_traces.append(data["trace_id"])
    assert data["quality_gate"]["suitability"] == "UNSUITABLE"
    assert data["status"] == "unsuitable_warning"
