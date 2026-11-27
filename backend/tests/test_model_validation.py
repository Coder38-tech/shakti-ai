import pytest
import os
import json
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_model_metrics_endpoint():
    """Verify that /api/v1/models/metrics returns real evaluation metrics and correct structure."""
    response = client.get("/api/v1/models/metrics")
    assert response.status_code == 200
    data = response.json()
    
    # 1. Intensity
    assert "intensity" in data
    assert isinstance(data["intensity"], dict)
    assert "MAE" in data["intensity"]
    assert data["intensity"]["MAE"] == 19.02
    assert data["intensity"]["RMSE"] == 22.88
    assert data["intensity"]["target_unit"] == "knots"
    
    # 2. Rapid Intensification
    assert "rapid_intensification" in data
    assert isinstance(data["rapid_intensification"], dict)
    assert "precision" in data["rapid_intensification"]
    assert data["rapid_intensification"]["precision"] == 0.1288
    assert data["rapid_intensification"]["recall"] == 0.8088
    assert data["rapid_intensification"]["roc_auc"] == 0.8301
    assert "confusion_matrix" in data["rapid_intensification"]
    
    # 3. Track Predictor
    assert "track_predictor" in data
    assert isinstance(data["track_predictor"], dict)
    assert data["track_predictor"]["error_12h_km"] == 84.71
    assert data["track_predictor"]["error_24h_km"] == 168.33
    assert data["track_predictor"]["error_48h_km"] == 354.39
    assert data["track_predictor"]["unit"] == "km"
    
    # 4. Center Detection
    assert "center_detector" in data
    assert isinstance(data["center_detector"], dict)
    assert data["center_detector"]["label"] == "Anchored Center Detection — Feasibility Evaluation"
    assert data["center_detector"]["mean_distance_error_km"] == 92.8
    assert data["center_detector"]["median_distance_error_km"] == 58.89
    assert data["center_detector"]["p25_distance_error_km"] == 37.73
    assert data["center_detector"]["p75_distance_error_km"] == 94.59
    assert data["center_detector"]["max_distance_error_km"] == 2948.55
    assert data["center_detector"]["test_samples"] == 2168

def test_ml_metrics_alias_endpoint():
    """Verify that /api/v1/ml/metrics also returns the identical metrics payload."""
    response = client.get("/api/v1/ml/metrics")
    assert response.status_code == 200
    data = response.json()
    assert "intensity" in data
    assert "track_predictor" in data
    assert "rapid_intensification" in data
    assert "center_detector" in data
