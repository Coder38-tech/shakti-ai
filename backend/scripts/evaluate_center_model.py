"""
SHAKTI AI — Cyclone Center Detection Model Test Evaluation Script
=================================================================
Module: backend.scripts.evaluate_center_model
Author: SHAKTI AI Core ML Engineering

Evaluates the candidate 4-channel CenterDetector checkpoint (best_candidate.pt)
exclusively on the unseen Phase 4.3 Test Split (2015-2016).
Calculates geographic Haversine distance errors (Mean, Median, Percentiles)
and prints sample diagnostic predictions.
"""

import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import sys
import json
import math
import numpy as np
import torch
from torch.utils.data import DataLoader

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.ml.center_detection import CenterDetector
from scripts.center_dataset import CycloneCenterDataset, resolve_dataset_paths

def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculates great-circle distance between two points on Earth using Haversine formula.
    Correctly handles longitude wrapping across the antimeridian (+/-180 deg).
    Radius of Earth R = 6371.0 km.
    """
    R = 6371.0  # Earth radius in km
    
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    
    # Wrap-around delta longitude to [-180, +180]
    diff_lon = lon2 - lon1
    while diff_lon > 180.0:
        diff_lon -= 360.0
    while diff_lon < -180.0:
        diff_lon += 360.0
    delta_lambda = math.radians(diff_lon)
    
    a = math.sin(delta_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * (math.sin(delta_lambda / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(max(0.0, min(1.0, a))), math.sqrt(max(0.0, min(1.0, 1.0 - a))))
    
    return R * c

def evaluate_center_model(
    checkpoint_path: str = None,
    manifest_path: str = None,
    batch_size: int = 32
):
    base_dir = os.path.dirname(os.path.dirname(__file__))
    if checkpoint_path is None:
        checkpoint_path = os.path.join(base_dir, "models", "center_detector", "best_candidate.pt")
    if manifest_path is None:
        manifest_path = os.path.join(base_dir, "data", "processed", "center_detection", "split_manifest.json")

    print("=" * 70)
    print("SHAKTI AI — CENTER DETECTOR TEST EVALUATION")
    print("=" * 70)
    print(f"Candidate Checkpoint: {checkpoint_path}")
    print(f"Manifest Path:        {manifest_path}")

    if not os.path.exists(checkpoint_path):
        raise FileNotFoundError(f"Candidate checkpoint not found at: {checkpoint_path}. Train the model first!")
    if not os.path.exists(manifest_path):
        raise FileNotFoundError(f"Split manifest not found at: {manifest_path}")

    # 1. Load Manifest
    with open(manifest_path, "r") as f:
        manifest = json.load(f)

    test_indices = manifest["splits"]["test"]["sample_indices"]
    test_storms = manifest["splits"]["test"]["storm_ids"]
    test_years = manifest["splits"]["test"]["year_range"]

    print(f"Test Split Scope:")
    print(f"  Year Range:    {test_years}")
    print(f"  Storm Count:   {len(test_storms)} storms")
    print(f"  Sample Count:  {len(test_indices)} samples")

    # 2. Load Dataset
    h5_path, npy_path = resolve_dataset_paths()
    test_dataset = CycloneCenterDataset(h5_path=h5_path, npy_path=npy_path, indices=test_indices)
    test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False)

    # 3. Load Model
    detector = CenterDetector()
    loaded_ok = detector.load(checkpoint_path)
    if not loaded_ok:
        raise RuntimeError(f"Failed to load candidate checkpoint: {detector.load_error}")
    
    model = detector.model
    device = detector.device
    model.eval()

    # 4. Evaluation Loop
    haversine_errors = []
    lat_errors = []
    lon_errors = []
    predictions_record = []
    invalid_predictions_count = 0

    print("\nRunning inference on Test Split...")
    with torch.no_grad():
        for batch_i, (images, targets) in enumerate(test_loader):
            images = images.to(device)
            outputs = model(images)
            
            # De-normalize predictions: [lat_norm * 90.0, lon_norm * 180.0]
            pred_lats = (outputs[:, 0] * 90.0).cpu().numpy()
            pred_lons = (outputs[:, 1] * 180.0).cpu().numpy()
            
            true_lats = (targets[:, 0] * 90.0).cpu().numpy()
            true_lons = (targets[:, 1] * 180.0).cpu().numpy()

            for i in range(len(pred_lats)):
                p_lat = float(pred_lats[i])
                p_lon = float(pred_lons[i])
                t_lat = float(true_lats[i])
                t_lon = float(true_lons[i])

                # Validity checks
                if math.isnan(p_lat) or math.isnan(p_lon) or math.isinf(p_lat) or math.isinf(p_lon):
                    invalid_predictions_count += 1
                    continue
                
                # Physical bounds clamp
                p_lat = max(-90.0, min(90.0, p_lat))
                p_lon = max(-180.0, min(180.0, p_lon))

                # Geographic Haversine Distance (km)
                dist_km = haversine_distance(t_lat, t_lon, p_lat, p_lon)
                
                # Component Absolute Errors (deg)
                lat_err = abs(t_lat - p_lat)
                
                diff_lon = abs(t_lon - p_lon)
                if diff_lon > 180.0:
                    diff_lon = 360.0 - diff_lon
                lon_err = diff_lon

                haversine_errors.append(dist_km)
                lat_errors.append(lat_err)
                lon_errors.append(lon_err)

                global_sample_idx = batch_i * batch_size + i
                predictions_record.append({
                    "test_idx": global_sample_idx,
                    "dataset_index": test_indices[global_sample_idx],
                    "true_lat": t_lat,
                    "true_lon": t_lon,
                    "pred_lat": p_lat,
                    "pred_lon": p_lon,
                    "error_km": dist_km
                })

    test_dataset.close()

    # 5. Metrics Computation
    h_arr = np.array(haversine_errors)
    mean_mde = float(np.mean(h_arr))
    median_mde = float(np.median(h_arr))
    min_mde = float(np.min(h_arr))
    max_mde = float(np.max(h_arr))
    p25_mde = float(np.percentile(h_arr, 25))
    p75_mde = float(np.percentile(h_arr, 75))

    mean_lat_mae = float(np.mean(lat_errors))
    mean_lon_mae = float(np.mean(lon_errors))

    print("=" * 70)
    print("FINAL TEST SPLIT EVALUATION RESULTS")
    print("=" * 70)
    print(f"Total Test Samples:        {len(h_arr)}")
    print(f"Invalid Predictions:       {invalid_predictions_count}")
    print(f"Mean Distance Error (MDE): {mean_mde:.2f} km")
    print(f"Median Distance Error:     {median_mde:.2f} km")
    print(f"25th Percentile Error:     {p25_mde:.2f} km")
    print(f"75th Percentile Error:     {p75_mde:.2f} km")
    print(f"Min Error:                 {min_mde:.2f} km")
    print(f"Max Error:                 {max_mde:.2f} km")
    print(f"Mean Latitude MAE:         {mean_lat_mae:.4f} degrees")
    print(f"Mean Longitude MAE:        {mean_lon_mae:.4f} degrees")
    print("=" * 70)

    # 6. Sample Test Predictions (Print 5 spread test examples)
    print("\nSAMPLE TEST PREDICTIONS (5 SPREAD EXAMPLES):")
    print("-" * 70)
    sample_indices = np.linspace(0, len(predictions_record) - 1, 5, dtype=int)
    
    # Reload metadata for these 5 samples
    ds_meta = CycloneCenterDataset(h5_path=h5_path, npy_path=npy_path, indices=test_indices)
    for s_idx in sample_indices:
        rec = predictions_record[s_idx]
        meta = ds_meta.get_metadata(s_idx)
        print(f"Sample #{s_idx:4d} (Dataset #{rec['dataset_index']:5d}) | Storm: {meta['storm_id']} ({meta['basin']}) | Time: {meta['timestamp']}")
        print(f"  Actual:    {rec['true_lat']:+6.2f}°N, {rec['true_lon']:+7.2f}°E")
        print(f"  Predicted: {rec['pred_lat']:+6.2f}°N, {rec['pred_lon']:+7.2f}°E")
        print(f"  Haversine Error: {rec['error_km']:.2f} km (Lat Err: {abs(rec['true_lat']-rec['pred_lat']):.2f}°, Lon Err: {abs(rec['true_lon']-rec['pred_lon']):.2f}°)")
        print("-" * 70)
    ds_meta.close()

    # 7. Model Reload Test
    print("\nMODEL RELOAD TEST:")
    reload_status = "FAILED"
    try:
        fresh_detector = CenterDetector()
        fresh_loaded = fresh_detector.load(checkpoint_path)
        if fresh_loaded:
            dummy_input = torch.rand(1, 4, 128, 128)
            pred = fresh_detector.predict(dummy_input)
            if (
                isinstance(pred, dict)
                and "latitude" in pred
                and "longitude" in pred
                and not math.isnan(pred["latitude"])
                and not math.isnan(pred["longitude"])
            ):
                reload_status = "PASSED"
                print(f"  Fresh Instance Load: SUCCESS")
                print(f"  Forward Pass Output: Lat={pred['latitude']}°N, Lon={pred['longitude']}°E (Confidence: {pred['confidence']})")
    except Exception as e:
        print(f"  Reload Error: {e}")
        reload_status = "FAILED"

    print(f"CHECKPOINT RELOAD: {reload_status}")
    print("=" * 70)

    # Save evaluation summary JSON
    eval_json_path = os.path.join(base_dir, "models", "center_detector", "evaluation_metrics.json")
    with open(eval_json_path, "w") as f:
        json.dump({
            "model_name": "CenterDetector-ResNet18-4Ch-Candidate",
            "checkpoint": checkpoint_path,
            "test_samples": len(h_arr),
            "invalid_predictions": invalid_predictions_count,
            "metrics": {
                "mean_distance_error_km": round(mean_mde, 2),
                "median_distance_error_km": round(median_mde, 2),
                "p25_distance_error_km": round(p25_mde, 2),
                "p75_distance_error_km": round(p75_mde, 2),
                "min_distance_error_km": round(min_mde, 2),
                "max_distance_error_km": round(max_mde, 2),
                "latitude_mae_deg": round(mean_lat_mae, 4),
                "longitude_mae_deg": round(mean_lon_mae, 4)
            },
            "checkpoint_reload_test": reload_status
        }, f, indent=2)
    print(f"Saved evaluation metrics to: {eval_json_path}")

    return {
        "mean_mde": mean_mde,
        "median_mde": median_mde,
        "lat_mae": mean_lat_mae,
        "lon_mae": mean_lon_mae,
        "reload_status": reload_status
    }

if __name__ == "__main__":
    evaluate_center_model()
