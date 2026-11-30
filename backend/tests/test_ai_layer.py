import pytest
import torch
from app.ml.service import MLPredictionService
from app.core.exceptions import ModelNotTrainedException

@pytest.fixture
def ml_service():
    return MLPredictionService()

def test_ml_unavailability():
    """
    Test that calling prediction on an unloaded/untrained model
    strictly throws ModelNotTrainedException instead of returning fabricated values.
    """
    svc = MLPredictionService()
    svc.center_detector.is_loaded = False
    svc.ri_predictor.is_loaded = False
    svc.intensity_estimator.is_loaded = False
    svc.track_predictor.is_loaded = False

    dummy_img = torch.full((1, 4, 128, 128), 0.5)

    with pytest.raises(ModelNotTrainedException) as exc_info:
        svc.get_center_detection(dummy_img, prev_lat=15.0, prev_lon=85.0)
    assert "not trained" in str(exc_info.value.message)

    with pytest.raises(ModelNotTrainedException) as exc_info:
        svc.get_rapid_intensification(torch.randn(1, 4))
    assert "not trained" in str(exc_info.value.message)
    
    with pytest.raises(ModelNotTrainedException) as exc_info:
        svc.get_intensity_estimation(torch.randn(1, 4))
    assert "not trained" in str(exc_info.value.message)
    
    with pytest.raises(ModelNotTrainedException) as exc_info:
        svc.get_track_prediction(torch.randn(1, 8, 4))
    assert "not trained" in str(exc_info.value.message)

def test_model_metadata(ml_service):
    meta = ml_service.center_detector.get_metadata()
    assert meta["task"] == "ANCHORED_CENTER_DETECTION"
    assert meta["version"] == "1.0.0"

    meta = ml_service.track_predictor.get_metadata()
    assert meta["task"] == "TRACK"
    assert meta["horizons_hours"] == [6, 12, 24, 48]
