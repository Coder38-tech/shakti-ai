import os
import torch
import torch.nn as nn
from typing import Dict, Any
from app.ml.base import BaseCycloneModel
from app.core.exceptions import ModelNotTrainedException

class RIPredictor(BaseCycloneModel):
    def __init__(self):
        super().__init__()
        # Binary classifier for Rapid Intensification (RI)
        # Expected features: [USA_LAT/30.0, (USA_LON-40.0)/60.0, USA_WIND/150.0, MONTH/12.0]
        self.model = nn.Sequential(
            nn.Linear(4, 64),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(64, 1),
            nn.Sigmoid()
        )
        
    def load(self, checkpoint_path: str = "models/rapid_intensification/best.pt") -> bool:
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
            raise ModelNotTrainedException(model_name="Rapid Intensification")

        input_data = input_data.to(self.device)
        with torch.no_grad():
            output = self.model(input_data)
            
        prob = float(output[0][0])
        return {
            "ri_probability": prob,
            "is_ri_expected": prob > 0.5
        }

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "name": "RIPrediction-v1",
            "version": "1.0.0",
            "task": "RI",
            "device": str(self.device)
        }
