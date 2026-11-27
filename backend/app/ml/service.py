import logging
from typing import Dict, Any, Optional
from app.ml.center_detection import AnchoredCenterDetector, CenterDetector
from app.ml.intensity import IntensityEstimator
from app.ml.rapid_intensification import RIPredictor
from app.ml.track import TrackPredictor
from app.core.exceptions import ModelNotTrainedException

logger = logging.getLogger(__name__)

class MLPredictionService:
    def __init__(self):
        # Instantiate models — Center Detector uses the Anchored model checkpoint
        self.center_detector = AnchoredCenterDetector()
        self.intensity_estimator = IntensityEstimator()
        self.ri_predictor = RIPredictor()
        self.track_predictor = TrackPredictor()
        
        # Load weights and report diagnostics
        logger.info("==================================================")
        logger.info("Initializing SHAKTI AI Machine Learning Models")
        logger.info("==================================================")
        
        models_to_load = [
            ("Center Detector (Anchored)", self.center_detector),
            ("Intensity", self.intensity_estimator),
            ("RI", self.ri_predictor),
            ("Track", self.track_predictor)
        ]
        
        for name, model in models_to_load:
            success = model.load()
            if success:
                logger.info(f"  {name}: LOADED [Device: {model.device}]")
            else:
                reason = getattr(model, "load_error", "Unknown error or checkpoint missing")
                logger.error(f"  {name}: FAILED - Reason: {reason}")
                
        logger.info("==================================================")

    def get_center_detection(
        self,
        image_tensor: Any,
        prev_lat: Optional[float] = None,
        prev_lon: Optional[float] = None,
        delta_time_hours: float = 3.0
    ) -> Dict[str, Any]:
        """
        Runs the AnchoredCenterDetector model with prior observation anchoring.
        """
        if not self.center_detector.is_loaded:
            raise ModelNotTrainedException(model_name="Anchored Center Detection")

        if isinstance(image_tensor, dict):
            return self.center_detector.predict(image_tensor)

        if prev_lat is None or prev_lon is None:
            raise ValueError("Anchored center detection requires 'prev_lat' and 'prev_lon' coordinates.")

        return self.center_detector.predict_displacement(
            image_tensor=image_tensor,
            prev_lat=prev_lat,
            prev_lon=prev_lon,
            delta_time_hours=delta_time_hours
        )

    def get_intensity_estimation(self, input_data: Any) -> Dict[str, Any]:
        return self.intensity_estimator.predict(input_data)

    def get_rapid_intensification(self, input_data: Any) -> Dict[str, Any]:
        return self.ri_predictor.predict(input_data)

    def get_track_prediction(self, input_data: Any) -> Dict[str, Any]:
        return self.track_predictor.predict(input_data)

ml_service = MLPredictionService()

