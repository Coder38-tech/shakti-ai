from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_api_returns_json():
    response = client.get("/api/v1/health/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ("operational", "degraded")
    assert "version" in data
    assert "components" in data


def test_health_database_component():
    response = client.get("/api/v1/health/")
    assert response.status_code == 200
    components = response.json()["components"]
    assert "database" in components
    assert components["database"]["status"] in ("operational", "down")


def test_health_cache_component():
    response = client.get("/api/v1/health/")
    assert response.status_code == 200
    components = response.json()["components"]
    assert "cache" in components
    assert components["cache"]["status"] in ("operational", "degraded")


def test_health_ml_and_ingestion_components():
    response = client.get("/api/v1/health/")
    assert response.status_code == 200
    components = response.json()["components"]
    for key in ("center_detector", "intensity_estimator", "ri_predictor", "track_predictor", "ingestion_service"):
        assert key in components
        assert "status" in components[key]

    ing_res = client.get("/api/v1/health/ingestion")
    assert ing_res.status_code == 200
    ing_data = ing_res.json()
    assert "operational_status" in ing_data
    assert "dataset_id" in ing_data
