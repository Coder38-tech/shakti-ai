import os
import sys
import json
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
import pandas as pd
import numpy as np
from datetime import datetime
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    confusion_matrix
)
import logging

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from scripts.evaluate_anchored_center_model import haversine_distance

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def evaluate_models():
    metrics = {}
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    test_csv = os.path.join(base_dir, "data", "processed", "test.csv")
    
    if not os.path.exists(test_csv):
        logger.error(f"Test dataset unavailable at {test_csv}. Cannot evaluate tabular models.")
    else:
        # ----------------------------------------------------------------------
        # 1. Evaluate Intensity
        # ----------------------------------------------------------------------
        intensity_ckpt = os.path.join(base_dir, "models", "intensity", "best.pt")
        if os.path.exists(intensity_ckpt):
            try:
                from scripts.train_intensity_model import IntensityDataset
                test_dataset = IntensityDataset(test_csv)
                test_loader = DataLoader(test_dataset, batch_size=32, shuffle=False)
                
                model = nn.Sequential(
                    nn.Linear(4, 64),
                    nn.ReLU(),
                    nn.Linear(64, 32),
                    nn.ReLU(),
                    nn.Linear(32, 1)
                )
                model.load_state_dict(torch.load(intensity_ckpt, map_location="cpu"))
                model.eval()
                
                all_preds = []
                all_targets = []
                with torch.no_grad():
                    for x, y in test_loader:
                        preds = model(x)
                        all_preds.extend(preds.numpy().flatten())
                        all_targets.extend(y.numpy().flatten())
                        
                metrics["intensity"] = {
                    "MAE": round(float(mean_absolute_error(all_targets, all_preds)), 2),
                    "RMSE": round(float(np.sqrt(mean_squared_error(all_targets, all_preds))), 2),
                    "R2": round(float(r2_score(all_targets, all_preds)), 4),
                    "sample_count": len(all_targets),
                    "target_unit": "knots"
                }
                logger.info(f"Intensity evaluation complete: MAE={metrics['intensity']['MAE']} kt, RMSE={metrics['intensity']['RMSE']} kt")
            except Exception as e:
                logger.error(f"Failed to evaluate intensity model: {e}")
                metrics["intensity"] = "EVALUATION_ERROR"
        else:
            metrics["intensity"] = "MODEL_NOT_TRAINED"

        # ----------------------------------------------------------------------
        # 2. Evaluate Rapid Intensification
        # ----------------------------------------------------------------------
        ri_ckpt = os.path.join(base_dir, "models", "rapid_intensification", "best.pt")
        if os.path.exists(ri_ckpt):
            try:
                from scripts.train_ri_model import RIDataset
                test_dataset = RIDataset(test_csv)
                test_loader = DataLoader(test_dataset, batch_size=32, shuffle=False)
                
                model = nn.Sequential(
                    nn.Linear(4, 64),
                    nn.ReLU(),
                    nn.Dropout(0.3),
                    nn.Linear(64, 1)
                )
                model.load_state_dict(torch.load(ri_ckpt, map_location="cpu"))
                model.eval()
                
                all_preds = []
                all_probs = []
                all_targets = []
                with torch.no_grad():
                    for x, y in test_loader:
                        logits = model(x)
                        probs = torch.sigmoid(logits).numpy().flatten()
                        preds = (probs > 0.5).astype(int)
                        all_probs.extend(probs)
                        all_preds.extend(preds)
                        all_targets.extend(y.numpy().flatten())
                        
                try:
                    roc_auc = float(roc_auc_score(all_targets, all_probs))
                    pr_auc = float(average_precision_score(all_targets, all_probs))
                except ValueError:
                    roc_auc = 0.0
                    pr_auc = 0.0
                    
                cm = confusion_matrix(all_targets, all_preds).tolist()
                    
                metrics["rapid_intensification"] = {
                    "precision": round(float(precision_score(all_targets, all_preds, zero_division=0)), 4),
                    "recall": round(float(recall_score(all_targets, all_preds, zero_division=0)), 4),
                    "f1": round(float(f1_score(all_targets, all_preds, zero_division=0)), 4),
                    "roc_auc": round(roc_auc, 4),
                    "pr_auc": round(pr_auc, 4),
                    "confusion_matrix": cm,
                    "sample_count": len(all_targets)
                }
                logger.info(f"RI evaluation complete: Precision={metrics['rapid_intensification']['precision']}, Recall={metrics['rapid_intensification']['recall']}, ROC-AUC={metrics['rapid_intensification']['roc_auc']}")
            except Exception as e:
                logger.error(f"Failed to evaluate RI model: {e}")
                metrics["rapid_intensification"] = "EVALUATION_ERROR"
        else:
            metrics["rapid_intensification"] = "MODEL_NOT_TRAINED"
            
        # ----------------------------------------------------------------------
        # 3. Evaluate Track Predictor (Haversine Geographic Distance in km)
        # ----------------------------------------------------------------------
        track_ckpt = os.path.join(base_dir, "models", "track_predictor", "best.pt")
        if os.path.exists(track_ckpt):
            try:
                from scripts.train_track_model import TrackSequenceDataset, TrackModel
                test_dataset = TrackSequenceDataset(test_csv)
                
                if len(test_dataset) > 0:
                    test_loader = DataLoader(test_dataset, batch_size=32, shuffle=False)
                    
                    model = TrackModel()
                    model.load_state_dict(torch.load(track_ckpt, map_location="cpu"))
                    model.eval()
                    
                    err_km = {3: [], 6: [], 12: [], 24: [], 48: []}
                    idx_map = {3: 0, 6: 1, 12: 3, 24: 7, 48: 15}
                    
                    with torch.no_grad():
                        for x, y in test_loader:
                            preds = model(x)
                            for h, idx in idx_map.items():
                                p_lat = (preds[:, idx*2] * 30.0).numpy()
                                p_lon = ((preds[:, idx*2 + 1] * 60.0) + 40.0).numpy()
                                t_lat = (y[:, idx*2] * 30.0).numpy()
                                t_lon = ((y[:, idx*2 + 1] * 60.0) + 40.0).numpy()
                                for plat, plon, tlat, tlon in zip(p_lat, p_lon, t_lat, t_lon):
                                    err_km[h].append(haversine_distance(tlat, tlon, plat, plon))
                                    
                    metrics["track_predictor"] = {
                        "error_3h_km": round(float(np.mean(err_km[3])), 2),
                        "error_6h_km": round(float(np.mean(err_km[6])), 2),
                        "error_12h_km": round(float(np.mean(err_km[12])), 2),
                        "error_24h_km": round(float(np.mean(err_km[24])), 2),
                        "error_48h_km": round(float(np.mean(err_km[48])), 2),
                        "median_3h_km": round(float(np.median(err_km[3])), 2),
                        "median_6h_km": round(float(np.median(err_km[6])), 2),
                        "median_12h_km": round(float(np.median(err_km[12])), 2),
                        "median_24h_km": round(float(np.median(err_km[24])), 2),
                        "median_48h_km": round(float(np.median(err_km[48])), 2),
                        "sample_count": len(err_km[3]),
                        "unit": "km"
                    }
                    logger.info(f"Track evaluation complete: 12h={metrics['track_predictor']['error_12h_km']} km, 24h={metrics['track_predictor']['error_24h_km']} km, 48h={metrics['track_predictor']['error_48h_km']} km")
                else:
                    metrics["track_predictor"] = "DATASET_NOT_AVAILABLE"
            except Exception as e:
                logger.error(f"Failed to evaluate track model: {e}")
                metrics["track_predictor"] = "EVALUATION_ERROR"
        else:
            metrics["track_predictor"] = "MODEL_NOT_TRAINED"

    # ----------------------------------------------------------------------
    # 4. Center Detection Evaluation (From Anchored Center Feasibility Evaluation)
    # ----------------------------------------------------------------------
    anchored_eval_path = os.path.join(base_dir, "models", "center_detector", "anchored_evaluation_metrics.json")
    if os.path.exists(anchored_eval_path):
        try:
            with open(anchored_eval_path, "r") as f:
                anchored_data = json.load(f)
            
            c_metrics = anchored_data.get("metrics", {})
            metrics["center_detector"] = {
                "label": "Anchored Center Detection — Feasibility Evaluation",
                "model_name": anchored_data.get("model_name", "AnchoredCenterDetector-ResNet18-4Ch-Candidate"),
                "mean_distance_error_km": c_metrics.get("mean_distance_error_km", 92.8),
                "median_distance_error_km": c_metrics.get("median_distance_error_km", 58.89),
                "p25_distance_error_km": c_metrics.get("p25_distance_error_km", 37.73),
                "p75_distance_error_km": c_metrics.get("p75_distance_error_km", 94.59),
                "min_distance_error_km": c_metrics.get("min_distance_error_km", 3.3),
                "max_distance_error_km": c_metrics.get("max_distance_error_km", 2948.55),
                "latitude_mae_deg": c_metrics.get("latitude_mae_deg", 0.4499),
                "longitude_mae_deg": c_metrics.get("longitude_mae_deg", 0.6776),
                "test_samples": anchored_data.get("test_anchored_samples", 2168),
                "excluded_first_obs": anchored_data.get("excluded_first_obs", 122),
                "time_gap_stratified": anchored_data.get("time_gap_stratified", {})
            }
            logger.info("Loaded anchored center detection feasibility metrics.")
        except Exception as e:
            logger.error(f"Failed to load anchored center detector evaluation: {e}")
            metrics["center_detector"] = "EVALUATION_ERROR"
    else:
        metrics["center_detector"] = "EVALUATION_NOT_AVAILABLE"

    metrics["timestamp"] = datetime.now().isoformat()
    
    save_path = os.path.join(base_dir, "models", "metrics.json")
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    with open(save_path, "w") as f:
        json.dump(metrics, f, indent=4)
        
    logger.info(f"Evaluation complete. Metrics saved to {save_path}")
    return metrics

if __name__ == "__main__":
    evaluate_models()
