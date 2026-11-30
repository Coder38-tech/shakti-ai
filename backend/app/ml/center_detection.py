import math
import os
import torch
import torch.nn as nn
from typing import Dict, Any, Union
from app.ml.base import BaseCycloneModel
from app.core.exceptions import ModelNotTrainedException

class BasicBlock(nn.Module):
    expansion = 1
    def __init__(self, in_planes: int, planes: int, stride: int = 1):
        super().__init__()
        self.conv1 = nn.Conv2d(in_planes, planes, kernel_size=3, stride=stride, padding=1, bias=False)
        self.bn1 = nn.BatchNorm2d(planes)
        self.relu = nn.ReLU(inplace=True)
        self.conv2 = nn.Conv2d(planes, planes, kernel_size=3, stride=1, padding=1, bias=False)
        self.bn2 = nn.BatchNorm2d(planes)
        self.downsample = None
        if stride != 1 or in_planes != planes:
            self.downsample = nn.Sequential(
                nn.Conv2d(in_planes, planes, kernel_size=1, stride=stride, bias=False),
                nn.BatchNorm2d(planes)
            )

    def forward(self, x):
        identity = x
        out = self.conv1(x)
        out = self.bn1(out)
        out = self.relu(out)
        out = self.conv2(out)
        out = self.bn2(out)
        if self.downsample is not None:
            identity = self.downsample(x)
        out += identity
        out = self.relu(out)
        return out

class ResNet18_4Channel(nn.Module):
    """
    Native 4-Channel ResNet-18 for Tropical Cyclone Center Detection.
    Accepts (B, 4, 128, 128) multi-spectral imagery (IR, WV, VIS, PMW)
    and outputs 2D normalized coordinates [latitude_norm, longitude_norm].
    """
    def __init__(self, num_classes: int = 2):
        super().__init__()
        self.in_planes = 64
        self.conv1 = nn.Conv2d(4, 64, kernel_size=7, stride=2, padding=3, bias=False)
        self.bn1 = nn.BatchNorm2d(64)
        self.relu = nn.ReLU(inplace=True)
        self.maxpool = nn.MaxPool2d(kernel_size=3, stride=2, padding=1)
        
        self.layer1 = self._make_layer(64, 2, stride=1)
        self.layer2 = self._make_layer(128, 2, stride=2)
        self.layer3 = self._make_layer(256, 2, stride=2)
        self.layer4 = self._make_layer(512, 2, stride=2)
        
        self.avgpool = nn.AdaptiveAvgPool2d((1, 1))
        self.fc = nn.Linear(512, num_classes)

    def _make_layer(self, planes: int, blocks: int, stride: int = 1):
        layers = [BasicBlock(self.in_planes, planes, stride)]
        self.in_planes = planes
        for _ in range(1, blocks):
            layers.append(BasicBlock(self.in_planes, planes, 1))
        return nn.Sequential(*layers)

    def forward(self, x):
        x = self.conv1(x)
        x = self.bn1(x)
        x = self.relu(x)
        x = self.maxpool(x)
        x = self.layer1(x)
        x = self.layer2(x)
        x = self.layer3(x)
        x = self.layer4(x)
        x = self.avgpool(x)
        x = torch.flatten(x, 1)
        x = self.fc(x)
        return x

class CenterDetector(BaseCycloneModel):
    """
    4-Channel ResNet18 Cyclone Center Detection Model.
    Ingests multi-spectral satellite imagery (IR, WV, VIS, PMW) and estimates
    storm center coordinates (latitude, longitude).
    """
    def __init__(self):
        super().__init__()
        self.model = ResNet18_4Channel(num_classes=2)
        
    def load(self, checkpoint_path: str = "models/center_detector/best.pt") -> bool:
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
            loaded = torch.load(checkpoint_path, map_location=self.device, weights_only=False)
            
            if isinstance(loaded, dict) and "model_state_dict" in loaded:
                state_dict = loaded["model_state_dict"]
            elif isinstance(loaded, dict) and "state_dict" in loaded:
                state_dict = loaded["state_dict"]
            else:
                state_dict = loaded

            self.model.load_state_dict(state_dict)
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
        if not isinstance(input_data, torch.Tensor) or not input_data.is_floating_point():
            return False
        if input_data.dim() == 3:
            if input_data.shape != (4, 128, 128):
                return False
        elif input_data.dim() == 4:
            if input_data.size(0) < 1 or input_data.shape[1:] != (4, 128, 128):
                return False
        else:
            return False
        if not bool(torch.isfinite(input_data).all().item()):
            return False
        min_v = float(input_data.min().item())
        max_v = float(input_data.max().item())
        return min_v >= 0.0 and max_v <= 1.0

    def predict(self, input_data: torch.Tensor) -> Dict[str, Any]:
        if not self.is_loaded:
            raise ModelNotTrainedException(model_name="Center Detection")
        
        if not self.validate_input(input_data):
            raise ValueError("Invalid input tensor. Expected finite float tensor of shape (B, 4, 128, 128) or (4, 128, 128) in [0.0, 1.0].")

        if input_data.dim() == 3:
            input_data = input_data.unsqueeze(0)

        input_data = input_data.to(self.device)
        with torch.no_grad():
            output = self.model(input_data)
        
        # Physical de-normalization: [lat_norm * 90.0, lon_norm * 180.0]
        pred_lat = float(output[0][0]) * 90.0
        pred_lon = float(output[0][1]) * 180.0

        pred_lat = max(-90.0, min(90.0, pred_lat))
        pred_lon = max(-180.0, min(180.0, pred_lon))

        return {
            "latitude": round(pred_lat, 4),
            "longitude": round(pred_lon, 4),
            "confidence": None
        }

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "name": "CenterDetection-v1",
            "version": "1.0.0",
            "task": "CENTER_DETECTION",
            "architecture": "ResNet18-4Channel",
            "channels": ["IR", "WV", "VIS", "PMW"],
            "input_shape": [4, 128, 128],
            "normalization": {"latitude": "lat / 90.0", "longitude": "lon / 180.0"},
            "device": str(self.device)
        }


class AnchoredResNet18_4Channel(nn.Module):
    """
    4-Channel ResNet18 with Kinematic Prior State Fusion for Anchored Center Detection.
    
    Visual Pathway:
        Input: (B, 4, 128, 128) -> ResNet18 Backbone -> 512-dim visual representation
    Prior Pathway:
        Input: (B, 3) [prior_lat/90, prior_lon/180, dt/24] -> Linear(3, 128) -> ReLU -> 128-dim
    Fusion:
        Concatenation (512 + 128 = 640) -> Linear(640, 128) -> ReLU -> Linear(128, 2)
    Output:
        [delta_lat_norm, delta_lon_norm] where delta = displacement / 10.0
    """
    def __init__(self):
        super().__init__()
        self.in_planes = 64
        self.conv1 = nn.Conv2d(4, 64, kernel_size=7, stride=2, padding=3, bias=False)
        self.bn1 = nn.BatchNorm2d(64)
        self.relu = nn.ReLU(inplace=True)
        self.maxpool = nn.MaxPool2d(kernel_size=3, stride=2, padding=1)

        self.layer1 = self._make_layer(64, 2, stride=1)
        self.layer2 = self._make_layer(128, 2, stride=2)
        self.layer3 = self._make_layer(256, 2, stride=2)
        self.layer4 = self._make_layer(512, 2, stride=2)

        self.avgpool = nn.AdaptiveAvgPool2d((1, 1))

        self.prior_fc = nn.Sequential(
            nn.Linear(3, 128),
            nn.ReLU(inplace=True)
        )

        self.head = nn.Sequential(
            nn.Linear(512 + 128, 128),
            nn.ReLU(inplace=True),
            nn.Linear(128, 2)
        )

    def _make_layer(self, planes: int, blocks: int, stride: int = 1):
        layers = [BasicBlock(self.in_planes, planes, stride)]
        self.in_planes = planes
        for _ in range(1, blocks):
            layers.append(BasicBlock(self.in_planes, planes, 1))
        return nn.Sequential(*layers)

    def forward(self, images: torch.Tensor, prior_state: torch.Tensor) -> torch.Tensor:
        # Visual Pathway
        x = self.conv1(images)
        x = self.bn1(x)
        x = self.relu(x)
        x = self.maxpool(x)
        x = self.layer1(x)
        x = self.layer2(x)
        x = self.layer3(x)
        x = self.layer4(x)
        x = self.avgpool(x)
        visual_feat = torch.flatten(x, 1) # (B, 512)

        # Prior Pathway
        prior_feat = self.prior_fc(prior_state) # (B, 128)

        # Multi-Modal Fusion & Regression Head
        fused = torch.cat([visual_feat, prior_feat], dim=1) # (B, 640)
        out = self.head(fused) # (B, 2)
        return out


class AnchoredCenterDetector(BaseCycloneModel):
    """
    Anchored / Relative Cyclone Center Detection Model.
    Ingests multi-spectral satellite imagery and previous known observation to
    predict the local displacement vector.
    """
    def __init__(self):
        super().__init__()
        self.model = AnchoredResNet18_4Channel()

    def load(self, checkpoint_path: str = "models/center_detector/anchored_best_candidate.pt") -> bool:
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
            loaded = torch.load(checkpoint_path, map_location=self.device, weights_only=False)

            if isinstance(loaded, dict) and "model_state_dict" in loaded:
                state_dict = loaded["model_state_dict"]
            elif isinstance(loaded, dict) and "state_dict" in loaded:
                state_dict = loaded["state_dict"]
            else:
                state_dict = loaded

            self.model.load_state_dict(state_dict)
            self.model.to(self.device)
            self.model.eval()
            self.is_loaded = True
            self.load_error = None
            return True
        except Exception as e:
            self.is_loaded = False
            self.load_error = str(e)
            return False

    def validate_image_tensor(self, image_tensor: Any) -> bool:
        """Validate satellite image tensor shape (B, 4, 128, 128), float dtype, finiteness, and [0, 1] bounds."""
        if not isinstance(image_tensor, torch.Tensor) or not image_tensor.is_floating_point():
            return False
        if image_tensor.dim() == 3:
            if image_tensor.shape != (4, 128, 128):
                return False
        elif image_tensor.dim() == 4:
            if image_tensor.size(0) < 1 or image_tensor.shape[1:] != (4, 128, 128):
                return False
        else:
            return False
        if not bool(torch.isfinite(image_tensor).all().item()):
            return False
        min_v = float(image_tensor.min().item())
        max_v = float(image_tensor.max().item())
        return min_v >= 0.0 and max_v <= 1.0

    def validate_input(self, input_data: Any) -> bool:
        if isinstance(input_data, dict):
            img = input_data.get("image")
            prev_lat = input_data.get("prev_lat")
            prev_lon = input_data.get("prev_lon")
            dt = input_data.get("delta_time_hours", 3.0)
        elif isinstance(input_data, tuple) and len(input_data) == 2:
            img, prior = input_data
            if not isinstance(prior, torch.Tensor) or prior.dim() != 2 or prior.size(1) != 3 or not bool(torch.isfinite(prior).all().item()):
                return False
            return self.validate_image_tensor(img)
        else:
            return False

        if not self.validate_image_tensor(img):
            return False
        if prev_lat is None or prev_lon is None or dt is None:
            return False
        return (
            math.isfinite(prev_lat)
            and math.isfinite(prev_lon)
            and math.isfinite(dt)
            and -90.0 <= prev_lat <= 90.0
            and -180.0 <= prev_lon <= 180.0
            and dt > 0.0
        )

    def predict_displacement(
        self,
        image_tensor: torch.Tensor,
        prev_lat: float,
        prev_lon: float,
        delta_time_hours: float
    ) -> Dict[str, Any]:
        if not self.is_loaded:
            raise ModelNotTrainedException(model_name="Anchored Center Detection")

        if not self.validate_image_tensor(image_tensor):
            raise ValueError(
                "Invalid satellite image tensor. Expected finite float tensor of shape (1, 4, 128, 128) in [0.0, 1.0]."
            )

        if (
            prev_lat is None
            or prev_lon is None
            or delta_time_hours is None
            or not (math.isfinite(prev_lat) and math.isfinite(prev_lon) and math.isfinite(delta_time_hours))
            or not (-90.0 <= prev_lat <= 90.0)
            or not (-180.0 <= prev_lon <= 180.0)
            or delta_time_hours <= 0.0
        ):
            raise ValueError("Invalid prior anchor coordinates or delta_time_hours.")

        if image_tensor.dim() == 3:
            image_tensor = image_tensor.unsqueeze(0)

        prior_tensor = torch.tensor([[
            prev_lat / 90.0,
            prev_lon / 180.0,
            delta_time_hours / 24.0
        ]], dtype=torch.float32)

        image_tensor = image_tensor.to(self.device)
        prior_tensor = prior_tensor.to(self.device)

        with torch.no_grad():
            output = self.model(image_tensor, prior_tensor)

        # De-normalize displacement: delta = output * 10.0
        pred_delta_lat = float(output[0][0]) * 10.0
        pred_delta_lon = float(output[0][1]) * 10.0
        if not (math.isfinite(pred_delta_lat) and math.isfinite(pred_delta_lon)):
            raise ValueError("AnchoredCenterDetector produced non-finite displacement output.")

        # Reconstruct geographic position
        pred_lat = prev_lat + pred_delta_lat
        pred_lon = prev_lon + pred_delta_lon

        # Longitude circular wrap
        while pred_lon > 180.0:
            pred_lon -= 360.0
        while pred_lon < -180.0:
            pred_lon += 360.0

        pred_lat = max(-90.0, min(90.0, pred_lat))

        return {
            "predicted_latitude": round(pred_lat, 4),
            "predicted_longitude": round(pred_lon, 4),
            "delta_latitude": round(pred_delta_lat, 4),
            "delta_longitude": round(pred_delta_lon, 4),
            "confidence": None
        }

    def predict(self, input_data: Any) -> Dict[str, Any]:
        if not isinstance(input_data, dict):
            raise ValueError("Input data must be a dictionary with 'image', 'prev_lat', 'prev_lon', 'delta_time_hours'")
        return self.predict_displacement(
            image_tensor=input_data["image"],
            prev_lat=input_data["prev_lat"],
            prev_lon=input_data["prev_lon"],
            delta_time_hours=input_data.get("delta_time_hours", 3.0)
        )

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "name": "AnchoredCenterDetection-v1",
            "version": "1.0.0",
            "task": "ANCHORED_CENTER_DETECTION",
            "architecture": "AnchoredResNet18-4Channel",
            "channels": ["IR", "WV", "VIS", "PMW"],
            "input_shape": [4, 128, 128],
            "prior_dim": 3,
            "fusion_dim": 640,
            "target_scale": 10.0,
            "device": str(self.device)
        }

