import os
import torch
import torch.nn as nn
from typing import Dict, Any
from app.ml.base import BaseCycloneModel
from app.core.exceptions import ModelNotTrainedException

class IntensityEstimator(BaseCycloneModel):
    def __init__(self):
        super().__init__()
        # Simple MLP for tabular features (expects 4 normalized features: Lat, Lon, Year, Month)
        self.model = nn.Sequential(
            nn.Linear(4, 64),
            nn.ReLU(),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, 1) # Predicts max sustained wind speed in knots
        )
        
    def load(self, checkpoint_path: str = "models/intensity/best.pt") -> bool:
        if not os.path.isabs(checkpoint_path):
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            alt_path = os.path.join(base_dir, checkpoint_path)
            if os.path.exists(alt_path):
                checkpoint_path = alt_path

        if not os.path.exists(checkpoint_path):
            self.is_loaded = False
            self.load_error = f"Checkpoint file not found: {checkpoint_path}"
            return False
            
        try:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self.model.load_state_dict(torch.load(checkpoint_path, map_location=self.device, weights_only=False))
            self.model.to(self.device)
            self.model.eval()
            self.is_loaded = True
            self.load_error = None
            return True
        except Exception as e:
            self.is_loaded = False
            self.load_error = str(e)
            return False

    def validate_input(self, input_data: torch.Tensor) -> bool:
        return isinstance(input_data, torch.Tensor) and input_data.dim() == 2 and input_data.size(1) == 4

    def predict(self, input_data: torch.Tensor) -> Dict[str, Any]:
        if not self.is_loaded:
            raise ModelNotTrainedException(model_name="Intensity Estimation")

        input_data = input_data.to(self.device)
        with torch.no_grad():
            output = self.model(input_data)
            
        wind_speed = float(output[0][0])
        return {
            "maximum_wind": wind_speed,
            "category": self._map_to_category(wind_speed)
        }
        
    def _map_to_category(self, wind_speed: float) -> str:
        if wind_speed < 31: return "Low Pressure Area"
        elif wind_speed < 49: return "Depression"
        elif wind_speed < 61: return "Deep Depression"
        elif wind_speed < 88: return "Cyclonic Storm"
        elif wind_speed < 117: return "Severe Cyclonic Storm"
        elif wind_speed < 166: return "Very Severe Cyclonic Storm"
        elif wind_speed < 221: return "Extremely Severe Cyclonic Storm"
        return "Super Cyclonic Storm"

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "name": "IntensityEstimation-v1",
            "version": "1.0.0",
            "task": "INTENSITY",
            "device": str(self.device)
        }
