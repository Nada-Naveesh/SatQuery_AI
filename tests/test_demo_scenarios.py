import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_get_demo_packages_endpoint():
    response = client.get("/api/demo-packages")
    assert response.status_code == 200
    data = response.json()
    assert "count" in data
    assert data["count"] >= 2
    
    pkg_ids = [p["id"] for p in data["packages"]]
    assert "gudlavalleru_urban_growth" not in pkg_ids
    assert "machilipatnam_coastal_change" in pkg_ids
    assert "godavari_basin_flood" in pkg_ids

    # Verify Machilipatnam package metrics
    mcp = next(p for p in data["packages"] if p["id"] == "machilipatnam_coastal_change")
    assert mcp["statistics"]["changed_area_ha"] > 0
    assert mcp["quality"]["valid_pixel_percentage"] > 0
    assert mcp["statistics"]["confidence_score"] > 0.7


def test_scenarios_lists_verified_packages():
    response = client.get("/api/scenarios")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    ids = [s["id"] for s in data]
    assert "gudlavalleru_urban_growth" not in ids
    assert "amaravati_corridor_growth" in ids
    assert "machilipatnam_coastal_change" in ids
    assert "godavari_basin_flood" in ids


def test_analyze_amaravati_corridor_growth():
    response = client.post(
        "/api/v1/analyze",
        data={
            "query": "What changed between 2025 and 2026 in Amaravati?",
            "scenario_id": "amaravati_corridor_growth",
            "task_hint": "change_detection"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["detected_task"] == "change_detection"
    
    # Check visual evidence
    vis = data["result"]["visual_evidence"]
    assert vis is not None
    assert vis["overlay_base64"] is not None
    assert vis["overlay_base64"].startswith("data:image/png;base64,")
    
    # Check metric summary & location
    metrics = vis["metric_summary"]
    assert metrics["total_changed_ha"] >= 0.0
    assert data["input_summary"]["location_available"] is True
    
    # Check confidence is dynamic and honest
    assert data["result"]["confidence_score"] > 0.75
    assert "hectares" in data["result"]["text_answer"] or "ha" in data["result"]["text_answer"]


def test_analyze_machilipatnam_coastal_change():
    response = client.post(
        "/api/v1/analyze",
        data={
            "query": "What new coastal infrastructure or breakwater structures were constructed?",
            "scenario_id": "machilipatnam_coastal_change",
            "task_hint": "change_detection"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    vis = data["result"]["visual_evidence"]
    assert vis["metric_summary"]["area_hectares"] > 50.0  # ~158.3 ha


def test_analyze_godavari_basin_flood():
    response = client.post(
        "/api/v1/analyze",
        data={
            "query": "Identify the submerged agricultural parcels and quantify flood inundation area in hectares.",
            "scenario_id": "godavari_basin_flood",
            "task_hint": "change_detection"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    vis = data["result"]["visual_evidence"]
    assert vis["metric_summary"]["area_hectares"] > 300.0  # ~627.5 ha
    assert vis["metric_summary"]["water_increase_hectares"] > 300.0
