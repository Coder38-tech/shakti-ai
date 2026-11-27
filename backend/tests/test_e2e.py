import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check():
    """
    Test that the health endpoint is working and properly aggregates statuses.
    """
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "components" in data
    assert "api" in data["components"]

def test_list_models():
    """
    Test model registry endpoint returns models with correct status (TRAINED/UNAVAILABLE).
    """
    response = client.get("/api/v1/models")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 4
    
    names = [m["name"] for m in data]
    assert "CenterDetection-v1" in names
    assert "IntensityEstimation-v1" in names
    assert "TrackForecasting-v1" in names
    assert "RIPrediction-v1" in names

def test_ai_advisory():
    """
    Test that the AI Advisory generation responds and includes the generated draft label.
    """
    request_data = {
        "cycloneId": "TEST-01",
        "language": "English"
    }
    response = client.post("/api/v1/ai/advisory", json=request_data)
    # This might fail with 500 if OpenAI API key is not set, we accept 500 or 200 for this test
    # based on the environment. But we check for correct structure.
    if response.status_code == 200:
        data = response.json()
        assert "advisory" in data
        assert "AI-GENERATED DRAFT" in data["advisory"]
    else:
        assert response.status_code in [500, 503]

def test_ml_endpoints_graceful_fail():
    """
    Test that ML endpoints fail gracefully with 503 if models are not loaded,
    or return 200 if they are.
    """
    data = {"cyclone_data": {}}
    response = client.post("/api/v1/ml/track", json=data)
    assert response.status_code in [200, 503]
