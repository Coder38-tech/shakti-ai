import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_api_returns_json():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "version" in data
    assert "components" in data

def test_health_database_api():
    response = client.get("/api/v1/health/database")
    # Will likely return "down" since DB isn't running in test env by default, but it should return 200 OK
    assert response.status_code == 200
    data = response.json()
    assert "status" in data

def test_health_redis_api():
    response = client.get("/api/v1/health/redis")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data

def test_health_ml_api():
    response = client.get("/api/v1/health/ml")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "degraded"
