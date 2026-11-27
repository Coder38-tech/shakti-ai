import os
import torch
import torch.nn as nn
from typing import Dict, Any
from app.ml.base import BaseCycloneModel
from app.core.exceptions import ModelNotTrainedException

class TrackPredictor(BaseCycloneModel):
    def __init__(self, input_size=4, hidden_size=128, num_layers=2):
        super().__init__()
        # LSTM for sequence prediction (lat, lon) over time
        self.lstm = nn.LSTM(input_size, hidden_size, num_layers, batch_first=True)
        # Outputs multiple timesteps (e.g., +3h, +6h, ..., +48h -> 16 steps)
        # For simplicity in this demo class, outputting 2 values (lat, lon) for 1 future step, 
        # actual implementation maps sequence to sequence.
        self.fc = nn.Linear(hidden_size, 2 * 16) # 16 steps * 2 (lat/lon)
        
    def load(self, checkpoint_path: str = "models/track_predictor/best.pt") -> bool:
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
            state = torch.load(checkpoint_path, map_location=self.device, weights_only=False)
            
            # Case 1: Combined state_dict (from MLTrainer / train_track_model.py)
            if isinstance(state, dict) and any(k.startswith("lstm.") for k in state):
                lstm_state = {k.replace('lstm.', ''): v for k, v in state.items() if k.startswith('lstm.')}
                fc_state = {k.replace('fc.', ''): v for k, v in state.items() if k.startswith('fc.')}
                self.lstm.load_state_dict(lstm_state)
                self.fc.load_state_dict(fc_state)
            # Case 2: Split files (checkpoint_path + '_lstm' and '_fc')
            elif os.path.exists(checkpoint_path + "_lstm") and os.path.exists(checkpoint_path + "_fc"):
                self.lstm.load_state_dict(torch.load(checkpoint_path + "_lstm", map_location=self.device, weights_only=False))
                self.fc.load_state_dict(torch.load(checkpoint_path + "_fc", map_location=self.device, weights_only=False))
            else:
                raise ValueError(f"State dict in {checkpoint_path} does not match expected TrackPredictor format.")
                
            self.lstm.to(self.device)
            self.fc.to(self.device)
            self.lstm.eval()
            self.fc.eval()
            self.is_loaded = True
            self.load_error = None
            return True
        except Exception as e:
            self.is_loaded = False
            self.load_error = str(e)
            return False

    def validate_input(self, input_data: torch.Tensor) -> bool:
        # Expect (Batch, Seq_Len, Features)
        return isinstance(input_data, torch.Tensor) and input_data.dim() == 3

    def predict(self, input_data: torch.Tensor) -> Dict[str, Any]:
        if not self.is_loaded:
            raise ModelNotTrainedException(model_name="Track Prediction")

        input_data = input_data.to(self.device)
        with torch.no_grad():
            out, _ = self.lstm(input_data)
            # Take last hidden state
            last_out = out[:, -1, :]
            pred = self.fc(last_out) # Shape: (B, 32)
            
        pred_flat = pred[0].cpu().numpy().tolist()
        
        # Format track points
        track = []
        for i in range(16):
            track.append({
                "forecast_hour": (i + 1) * 3,
                "latitude": pred_flat[i*2],
                "longitude": pred_flat[i*2 + 1]
            })
            
        return {
            "forecast_track": track
        }

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "name": "TrackForecasting-v1",
            "version": "1.0.0",
            "task": "TRACK",
            "device": str(self.device)
        }
