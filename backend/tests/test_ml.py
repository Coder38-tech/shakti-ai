import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_ml_predict_center_with_prior_coordinates():
    # Calling with valid prior coordinates and valid (4, 128, 128) satellite image
    valid_image = [[[[0.5] * 128 for _ in range(128)] for _ in range(4)]][0]
    response = client.post("/api/v1/ml/predict/center", json={
        "latitude": 15.0,
        "longitude": 85.0,
        "delta_time_hours": 3.0,
        "image": valid_image,
    })
    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "MODEL_PREDICTED_ANCHORED"
    assert data["status"] == "PREDICTED"
    assert data["data_available"] is True
    assert data["confidence"] is None
    assert data["confidence_status"] == "UNCALIBRATED"


def test_ml_predict_center_without_image_returns_unavailable():
    response = client.post("/api/v1/ml/predict/center", json={
        "latitude": 15.0,
        "longitude": 85.0,
        "delta_time_hours": 3.0,
    })
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "SATELLITE_UNAVAILABLE"
    assert data["source"] == "IMAGE_NOT_PROVIDED"
    assert data["data_available"] is False


def test_ml_predict_center_fallback_when_no_anchor():
    # Calling without any prior coordinates or prior cyclone record
    response = client.post("/api/v1/ml/predict/center", json={
        "cyclone_id": "NON_EXISTENT_CYCLONE_ID"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "FALLBACK_NO_ANCHOR"
    assert data["status"] == "INITIAL_OBSERVATION_NO_ANCHOR"
    assert data["latitude"] is None
    assert data["longitude"] is None

def test_models_list_api():
    response = client.get("/api/v1/models")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 4
    for model_info in data:
        assert "name" in model_info
        assert "status" in model_info

