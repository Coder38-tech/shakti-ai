import pytest
import torch
from app.ml.service import MLPredictionService
from app.core.exceptions import ModelNotTrainedException

@pytest.fixture
def ml_service():
    return MLPredictionService()

def test_ml_unavailability(ml_service):
    """
    Test that calling prediction on an untrained architecture
    strictly throws ModelNotTrainedException.
    This guarantees GPT-5.6 will not receive fabricated values.
    """
    dummy_input = torch.randn(1, 3, 224, 224)
    
    with pytest.raises(ModelNotTrainedException) as exc_info:
        ml_service.get_center_detection(dummy_input)
    assert "not trained" in str(exc_info.value.message)

    with pytest.raises(ModelNotTrainedException) as exc_info:
        ml_service.get_rapid_intensification(torch.randn(1, 15))
    assert "not trained" in str(exc_info.value.message)
    
    with pytest.raises(ModelNotTrainedException) as exc_info:
        ml_service.get_intensity_estimation(torch.randn(1, 10))
    assert "not trained" in str(exc_info.value.message)
    
    with pytest.raises(ModelNotTrainedException) as exc_info:
        ml_service.get_track_prediction(torch.randn(1, 5, 6))
    assert "not trained" in str(exc_info.value.message)

def test_model_metadata(ml_service):
    meta = ml_service.center_detector.get_metadata()
    assert meta["task"] == "CENTER_DETECTION"
    assert meta["version"] == "1.0.0"

    meta = ml_service.track_predictor.get_metadata()
    assert meta["task"] == "TRACK"
