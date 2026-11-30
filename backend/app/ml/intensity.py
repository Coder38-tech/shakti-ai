import math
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

    def validate_input(self, input_data: Any) -> bool:
        if not isinstance(input_data, torch.Tensor):
            return False
        if input_data.dim() != 2 or input_data.size(0) < 1 or input_data.size(1) != 4:
            return False
        if not input_data.is_floating_point():
            return False
        return bool(torch.isfinite(input_data).all().item())

    def predict(self, input_data: torch.Tensor) -> Dict[str, Any]:
        if not self.is_loaded:
            raise ModelNotTrainedException(model_name="Intensity Estimation")

        if not self.validate_input(input_data):
            raise ValueError(
                "Invalid intensity input tensor. Expected finite float tensor of shape (B, 4)."
            )

        input_data = input_data.to(self.device)
        with torch.no_grad():
            output = self.model(input_data)

        raw_wind_knots = float(output[0][0])
        if not math.isfinite(raw_wind_knots):
            raise ValueError("Intensity model produced a non-finite wind output.")

        # Model was trained on IBTrACS USA_WIND in knots; clamp non-physical negative outputs to 0.
        wind_knots = max(0.0, raw_wind_knots)
        wind_kmh = round(wind_knots * 1.852, 2)

        return {
            "maximum_wind": round(wind_knots, 2),
            "maximum_wind_knots": round(wind_knots, 2),
            "maximum_wind_kmh": wind_kmh,
            "wind_unit": "km/h",
            "model_output_unit": "knots",
            "category": self._map_to_category(wind_kmh),
        }

    def _map_to_category(self, wind_speed_kmh: float) -> str:
        """Map sustained wind speed in km/h to official IMD cyclonic intensity categories."""
        if wind_speed_kmh < 31.0:
            return "Low Pressure Area"
        elif wind_speed_kmh < 50.0:
            return "Depression"
        elif wind_speed_kmh < 62.0:
            return "Deep Depression"
        elif wind_speed_kmh < 89.0:
            return "Cyclonic Storm"
        elif wind_speed_kmh < 118.0:
            return "Severe Cyclonic Storm"
        elif wind_speed_kmh < 166.0:
            return "Very Severe Cyclonic Storm"
        elif wind_speed_kmh < 222.0:
            return "Extremely Severe Cyclonic Storm"
        return "Super Cyclonic Storm"

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "name": "IntensityEstimation-v1",
            "version": "1.0.0",
            "task": "INTENSITY",
            "output_unit": "knots",
            "device": str(self.device)
        }
