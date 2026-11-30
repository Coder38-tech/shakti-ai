import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check():
    """
    Test that the health endpoint is working and properly aggregates component statuses.
    """
    response = client.get("/api/v1/health/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ["operational", "degraded"]
    assert "components" in data
    assert "database" in data["components"]
    assert "ingestion_service" in data["components"]

def test_list_models():
    """
    Test model registry endpoint returns models with correct status (ACTIVE/NOT_TRAINED).
    """
    response = client.get("/api/v1/models/")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 4
    
    names = [m["name"] for m in data]
    assert "CenterDetection-v1" in names
    assert "IntensityEstimation-v1" in names
    assert "TrackForecasting-v1" in names
    assert "RIPrediction-v1" in names

def test_ai_status_endpoint():
    """
    Test that the AI status endpoint responds with availability metadata.
    """
    response = client.get("/api/v1/ai/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "available"
    assert "SHAKTI AI" in data["service"]

def test_ml_track_endpoint_validation_and_prediction():
    """
    Test that /api/v1/ml/predict/track validates input sequence length and returns
    a valid forecast (200) or graceful model unavailable response (503).
    """
    invalid_payload = {
        "cyclone_id": "TEST-E2E",
        "observations": []
    }
    bad_res = client.post("/api/v1/ml/predict/track", json=invalid_payload)
    assert bad_res.status_code == 422

    valid_payload = {
        "cyclone_id": "TEST-E2E",
        "observations": [
            {
                "latitude": 12.0 + (i * 0.3),
                "longitude": 84.0 + (i * 0.2),
                "wind_knots": 45.0 + (i * 3.0),
                "pressure_hpa": 996.0 - (i * 2.0),
            }
            for i in range(8)
        ],
    }
    response = client.post("/api/v1/ml/predict/track", json=valid_payload)
    assert response.status_code in [200, 503]
    if response.status_code == 200:
        data = response.json()
        assert data["cyclone_id"] == "TEST-E2E"
        assert len(data["forecast"]) == 4
        assert [pt["lead_hours"] for pt in data["forecast"]] == [6, 12, 24, 48]
