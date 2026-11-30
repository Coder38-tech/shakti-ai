import math
import os
import torch
import torch.nn as nn
from typing import Dict, Any
from app.ml.base import BaseCycloneModel
from app.core.exceptions import ModelNotTrainedException

# Validation-only Platt scaling parameters fit on backend/data/processed/val.csv (N=1253, base_rate=0.067).
# Corrects the upward probability distortion introduced by BCEWithLogitsLoss(pos_weight=neg/pos) during training.
PLATT_COEF: float = 0.783377
PLATT_INTERCEPT: float = -2.667954
# Max-F1 operating threshold selected on the validation set precision-recall curve (zero test-set leakage).
CALIBRATED_DECISION_THRESHOLD: float = 0.0968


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

    def validate_input(self, input_data: Any) -> bool:
        if not isinstance(input_data, torch.Tensor) or not input_data.is_floating_point():
            return False
        if input_data.dim() != 2 or input_data.size(0) < 1 or input_data.size(1) != 4:
            return False
        if not bool(torch.isfinite(input_data).all().item()):
            return False
        # Wind normalized feature (index 2) must be non-negative; month normalized (index 3) in (0, 1]
        wind_norm = float(input_data[0][2].item())
        month_norm = float(input_data[0][3].item())
        return wind_norm >= 0.0 and 0.0 < month_norm <= 1.0

    def predict(self, input_data: torch.Tensor) -> Dict[str, Any]:
        if not self.is_loaded:
            raise ModelNotTrainedException(model_name="Rapid Intensification")

        if not self.validate_input(input_data):
            raise ValueError(
                "Invalid RI input tensor. Expected finite float tensor of shape (B, 4) with non-negative wind and valid month."
            )

        input_data = input_data.to(self.device)
        with torch.no_grad():
            # Extract pre-sigmoid logit and raw sigmoid probability without altering checkpoint weights
            logits = self.model[:-1](input_data)
            raw_logit = float(logits[0][0])
            raw_prob = float(torch.sigmoid(logits)[0][0])

        if not (math.isfinite(raw_logit) and math.isfinite(raw_prob)):
            raise ValueError("RIPredictor produced non-finite output.")

        cal_logit = (PLATT_COEF * raw_logit) + PLATT_INTERCEPT
        calibrated_prob = 1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, cal_logit))))

        return {
            "ri_probability": round(calibrated_prob, 4),
            "raw_probability": round(raw_prob, 4),
            "calibrated_probability": round(calibrated_prob, 4),
            "decision_threshold": CALIBRATED_DECISION_THRESHOLD,
            "is_ri_expected": calibrated_prob >= CALIBRATED_DECISION_THRESHOLD,
            "calibration_status": "PLATT_SCALED_VAL_SET",
            "calibration_note": (
                "Platt-scaled on validation split (Brier 0.2254 -> 0.0597; val threshold 0.0968). "
                "Model uses 4 static features only (no SST/shear/pressure tendency) and exhibits low precision (~0.15 val)."
            ),
        }

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "name": "RIPrediction-v1",
            "version": "1.0.0",
            "task": "RI",
            "calibration_status": "PLATT_SCALED_VAL_SET",
            "decision_threshold": CALIBRATED_DECISION_THRESHOLD,
            "device": str(self.device)
        }
