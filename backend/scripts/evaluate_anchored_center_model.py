"""
SHAKTI AI — Anchored Cyclone Center Detection Evaluation Script
==============================================================
Module: backend.scripts.evaluate_anchored_center_model
Author: SHAKTI AI Core ML Engineering

Evaluates the candidate AnchoredCenterDetector checkpoint (anchored_best_candidate.pt)
on the unseen Phase 4.3 Test Split. Calculates reconstructed geographic Haversine
distance errors, time-gap stratified performance, movement sanity checks, and
sample diagnostic predictions.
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
from app.ml.center_detection import AnchoredCenterDetector
from scripts.center_dataset import (
    AnchoredCycloneCenterDataset,
    resolve_dataset_paths,
    wrap_longitude,
    compute_wrapped_delta_lon
)

def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculates great-circle distance between two points on Earth using Haversine formula."""
    R = 6371.0  # Earth radius in km
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)

    diff_lon = wrap_longitude(lon2 - lon1)
    delta_lambda = math.radians(diff_lon)

    a = math.sin(delta_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * (math.sin(delta_lambda / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(max(0.0, min(1.0, a))), math.sqrt(max(0.0, min(1.0, 1.0 - a))))
    return R * c

def evaluate_anchored_center_model(
    checkpoint_path: str = None,
    manifest_path: str = None,
    batch_size: int = 32
):
    base_dir = os.path.dirname(os.path.dirname(__file__))
    if checkpoint_path is None:
        checkpoint_path = os.path.join(base_dir, "models", "center_detector", "anchored_best_candidate.pt")
    if manifest_path is None:
        manifest_path = os.path.join(base_dir, "data", "processed", "center_detection", "split_manifest.json")

    print("=" * 70)
    print("SHAKTI AI — ANCHORED CENTER DETECTOR TEST EVALUATION")
    print("=" * 70)
    print(f"Candidate Checkpoint: {checkpoint_path}")
    print(f"Manifest Path:        {manifest_path}")

    if not os.path.exists(checkpoint_path):
        raise FileNotFoundError(f"Anchored checkpoint not found at: {checkpoint_path}. Train the model first!")
    if not os.path.exists(manifest_path):
        raise FileNotFoundError(f"Split manifest not found at: {manifest_path}")

    # 1. Load Manifest
    with open(manifest_path, "r") as f:
        manifest = json.load(f)

    test_raw_indices = manifest["splits"]["test"]["sample_indices"]
    test_storms = set(manifest["splits"]["test"]["storm_ids"])
    test_years = manifest["splits"]["test"]["year_range"]

    # 2. Create Anchored Test Dataset
    h5_path, npy_path = resolve_dataset_paths()
    test_dataset = AnchoredCycloneCenterDataset(
        h5_path=h5_path,
        npy_path=npy_path,
        indices=test_raw_indices,
        filter_first_obs=True
    )
    test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False)

    print(f"Test Split Scope:")
    print(f"  Year Range:               {test_years}")
    print(f"  Storm Count:              {len(test_storms)} storms")
    print(f"  Total Raw Test Samples:   {len(test_raw_indices)}")
    print(f"  Anchored Test Samples:    {len(test_dataset)}")
    print(f"  Excluded First Obs:       {len(test_dataset.excluded_first_obs_indices)}")

    # 3. Leakage Verification on Test Dataset
    for rec in test_dataset.anchored_records:
        assert rec["storm_id"] in test_storms, f"Leakage: storm {rec['storm_id']} not in test storms!"
    print("Leakage verification: PASSED (All test samples strictly confined to test partition)")

    # 4. Load Model
    detector = AnchoredCenterDetector()
    loaded_ok = detector.load(checkpoint_path)
    if not loaded_ok:
        raise RuntimeError(f"Failed to load candidate checkpoint: {detector.load_error}")

    model = detector.model
    device = detector.device
    model.eval()

    # 5. Evaluation Loop
    haversine_errors = []
    lat_errors = []
    lon_errors = []
    pred_movements = []
    actual_movements = []
    records = []

    invalid_nan_inf_count = 0
    raw_lon_outside_count = 0

    print("\nRunning inference on Anchored Test Split...")
    with torch.no_grad():
        for batch_i, (images, prior_states, delta_targets) in enumerate(test_loader):
            images = images.to(device)
            prior_states = prior_states.to(device)

            outputs = model(images, prior_states)

            # Outputs are [delta_lat / 10.0, delta_lon / 10.0]
            pred_delta_lats = (outputs[:, 0] * 10.0).cpu().numpy()
            pred_delta_lons = (outputs[:, 1] * 10.0).cpu().numpy()

            for i in range(len(pred_delta_lats)):
                global_idx = batch_i * batch_size + i
                meta = test_dataset.get_metadata(global_idx)

                p_d_lat = float(pred_delta_lats[i])
                p_d_lon = float(pred_delta_lons[i])

                if math.isnan(p_d_lat) or math.isnan(p_d_lon) or math.isinf(p_d_lat) or math.isinf(p_d_lon):
                    invalid_nan_inf_count += 1
                    continue

                prev_lat = meta["previous_latitude"]
                prev_lon = meta["previous_longitude"]
                true_lat = meta["current_latitude"]
                true_lon = meta["current_longitude"]
                dt_h = meta["delta_time_hours"]

                # Reconstruct predicted position
                p_lat = prev_lat + p_d_lat
                raw_p_lon = prev_lon + p_d_lon
                if raw_p_lon < -180.0 or raw_p_lon > 180.0:
                    raw_lon_outside_count += 1

                p_lon = wrap_longitude(raw_p_lon)
                p_lat = max(-90.0, min(90.0, p_lat))

                # Distance errors
                dist_km = haversine_distance(true_lat, true_lon, p_lat, p_lon)
                lat_err = abs(true_lat - p_lat)
                lon_err = abs(compute_wrapped_delta_lon(true_lon, p_lon))

                # Movement distances
                pred_move_km = haversine_distance(prev_lat, prev_lon, p_lat, p_lon)
                actual_move_km = haversine_distance(prev_lat, prev_lon, true_lat, true_lon)

                haversine_errors.append(dist_km)
                lat_errors.append(lat_err)
                lon_errors.append(lon_err)
                pred_movements.append(pred_move_km)
                actual_movements.append(actual_move_km)

                records.append({
                    "test_idx": int(global_idx),
                    "dataset_index": int(meta["dataset_index"]),
                    "storm_id": str(meta["storm_id"]),
                    "prev_ts": str(meta["previous_timestamp"]),
                    "curr_ts": str(meta["current_timestamp"]),
                    "delta_time_hours": float(dt_h),
                    "prev_lat": float(prev_lat),
                    "prev_lon": float(prev_lon),
                    "true_lat": float(true_lat),
                    "true_lon": float(true_lon),
                    "pred_lat": float(p_lat),
                    "pred_lon": float(p_lon),
                    "actual_delta_lat": float(meta["delta_latitude"]),
                    "actual_delta_lon": float(meta["delta_longitude"]),
                    "pred_delta_lat": float(p_d_lat),
                    "pred_delta_lon": float(p_d_lon),
                    "actual_move_km": float(actual_move_km),
                    "pred_move_km": float(pred_move_km),
                    "error_km": float(dist_km)
                })

    test_dataset.close()

    # 6. Overall Metrics
    h_arr = np.array(haversine_errors)
    mean_mde = float(np.mean(h_arr))
    median_mde = float(np.median(h_arr))
    p25_mde = float(np.percentile(h_arr, 25))
    p75_mde = float(np.percentile(h_arr, 75))
    min_mde = float(np.min(h_arr))
    max_mde = float(np.max(h_arr))

    mean_lat_mae = float(np.mean(lat_errors))
    mean_lon_mae = float(np.mean(lon_errors))

    print("\n" + "=" * 70)
    print("FINAL TEST SPLIT EVALUATION RESULTS (ANCHORED MODEL)")
    print("=" * 70)
    print(f"Total Anchored Test Samples:   {len(h_arr)}")
    print(f"Invalid Predictions (NaN/Inf): {invalid_nan_inf_count}")
    print(f"Mean Distance Error (MDE):     {mean_mde:.2f} km")
    print(f"Median Distance Error:         {median_mde:.2f} km")
    print(f"25th Percentile Error:         {p25_mde:.2f} km")
    print(f"75th Percentile Error:         {p75_mde:.2f} km")
    print(f"Min Error:                     {min_mde:.2f} km")
    print(f"Max Error:                     {max_mde:.2f} km")
    print(f"Latitude MAE:                  {mean_lat_mae:.4f} degrees")
    print(f"Wrapped Longitude MAE:         {mean_lon_mae:.4f} degrees")
    print("=" * 70)

    # 7. Time-Gap Stratified Metrics
    time_buckets = [
        {"name": "dt <= 3 hours", "filter": lambda r: r["delta_time_hours"] <= 3.0},
        {"name": "3 < dt <= 6 hours", "filter": lambda r: 3.0 < r["delta_time_hours"] <= 6.0},
        {"name": "6 < dt <= 12 hours", "filter": lambda r: 6.0 < r["delta_time_hours"] <= 12.0},
        {"name": "12 < dt <= 24 hours", "filter": lambda r: 12.0 < r["delta_time_hours"] <= 24.0},
        {"name": "dt > 24 hours", "filter": lambda r: r["delta_time_hours"] > 24.0}
    ]

    stratified_results = {}
    print("\nTIME-GAP STRATIFIED PERFORMANCE:")
    print("-" * 70)
    for b in time_buckets:
        b_records = [r for r in records if b["filter"](r)]
        if b_records:
            b_errs = [r["error_km"] for r in b_records]
            b_mean = float(np.mean(b_errs))
            b_med = float(np.median(b_errs))
            stratified_results[b["name"]] = {
                "sample_count": len(b_records),
                "mean_haversine_error_km": round(b_mean, 2),
                "median_haversine_error_km": round(b_med, 2)
            }
            print(f"  {b['name']:<24} | Samples: {len(b_records):4d} | Mean Error: {b_mean:7.2f} km | Median Error: {b_med:7.2f} km")
        else:
            stratified_results[b["name"]] = {"sample_count": 0, "mean_haversine_error_km": 0.0, "median_haversine_error_km": 0.0}
            print(f"  {b['name']:<24} | Samples:    0 | No observations in split")

    # 8. Movement Sanity Checks
    p_move = np.array(pred_movements)
    a_move = np.array(actual_movements)
    movement_sanity = {
        "mean_predicted_movement_km": round(float(np.mean(p_move)), 2),
        "median_predicted_movement_km": round(float(np.median(p_move)), 2),
        "mean_actual_movement_km": round(float(np.mean(a_move)), 2),
        "median_actual_movement_km": round(float(np.median(a_move)), 2),
        "raw_lon_outside_range_before_wrap": raw_lon_outside_count,
        "invalid_predictions_count": invalid_nan_inf_count
    }
    print("\nMOVEMENT SANITY CHECK:")
    print("-" * 70)
    print(f"  Mean Movement:   Actual = {movement_sanity['mean_actual_movement_km']:.2f} km | Predicted = {movement_sanity['mean_predicted_movement_km']:.2f} km")
    print(f"  Median Movement: Actual = {movement_sanity['median_actual_movement_km']:.2f} km | Predicted = {movement_sanity['median_predicted_movement_km']:.2f} km")

    # 9. 10 Detailed Qualitative Sample Predictions
    print("\n10 QUALITATIVE TEST SAMPLE PREDICTIONS (CROSS-BUCKET SPREAD):")
    print("-" * 70)
    sample_indices = np.linspace(0, len(records) - 1, 10, dtype=int)
    sample_records_out = []
    for s_idx in sample_indices:
        r = records[s_idx]
        sample_records_out.append(r)
        print(f"Sample #{s_idx:4d} | Storm {r['storm_id']} | Prev: {r['prev_ts']} -> Curr: {r['curr_ts']} (dt = {r['delta_time_hours']:.1f}h)")
        print(f"  Prev Fix:    {r['prev_lat']:+6.2f} deg N, {r['prev_lon']:+7.2f} deg E")
        print(f"  Actual Curr: {r['true_lat']:+6.2f} deg N, {r['true_lon']:+7.2f} deg E  (Displacement: {r['actual_move_km']:.1f} km, d_lat: {r['actual_delta_lat']:+.2f} deg, d_lon: {r['actual_delta_lon']:+.2f} deg)")
        print(f"  Pred Curr:   {r['pred_lat']:+6.2f} deg N, {r['pred_lon']:+7.2f} deg E  (Displacement: {r['pred_move_km']:.1f} km, d_lat: {r['pred_delta_lat']:+.2f} deg, d_lon: {r['pred_delta_lon']:+.2f} deg)")
        print(f"  Haversine Error: {r['error_km']:.2f} km (Lat Err: {abs(r['true_lat']-r['pred_lat']):.2f} deg, Lon Err: {abs(compute_wrapped_delta_lon(r['true_lon'], r['pred_lon'])):.2f} deg)")
        print("-" * 70)

    # 10. Model Reload Test
    print("\nMODEL RELOAD TEST:")
    reload_status = "FAILED"
    try:
        fresh_detector = AnchoredCenterDetector()
        fresh_loaded = fresh_detector.load(checkpoint_path)
        if fresh_loaded:
            dummy_img = torch.rand(1, 4, 128, 128)
            pred = fresh_detector.predict_displacement(
                image_tensor=dummy_img,
                prev_lat=15.0,
                prev_lon=85.0,
                delta_time_hours=3.0
            )
            if (
                isinstance(pred, dict)
                and "predicted_latitude" in pred
                and "predicted_longitude" in pred
                and not math.isnan(pred["predicted_latitude"])
                and not math.isnan(pred["predicted_longitude"])
            ):
                reload_status = "PASSED"
                print(f"  Fresh Instance Load: SUCCESS")
                print(f"  Forward Pass Output: Lat={pred['predicted_latitude']} deg N, Lon={pred['predicted_longitude']} deg E (d_lat: {pred['delta_latitude']} deg, d_lon: {pred['delta_longitude']} deg)")
    except Exception as e:
        print(f"  Reload Error: {e}")
        reload_status = "FAILED"


    print(f"CHECKPOINT RELOAD: {reload_status}")
    print("=" * 70)

    # Save evaluation metrics JSON
    eval_json_path = os.path.join(base_dir, "models", "center_detector", "anchored_evaluation_metrics.json")
    with open(eval_json_path, "w") as f:
        json.dump({
            "model_name": "AnchoredCenterDetector-ResNet18-4Ch-Candidate",
            "checkpoint": checkpoint_path,
            "test_anchored_samples": len(h_arr),
            "excluded_first_obs": len(test_dataset.excluded_first_obs_indices),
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
            "time_gap_stratified": stratified_results,
            "movement_sanity": movement_sanity,
            "sample_predictions": sample_records_out,
            "checkpoint_reload_test": reload_status
        }, f, indent=2)
    print(f"Saved evaluation metrics to: {eval_json_path}")

    return {
        "mean_mde": mean_mde,
        "median_mde": median_mde,
        "lat_mae": mean_lat_mae,
        "lon_mae": mean_lon_mae,
        "stratified": stratified_results,
        "sanity": movement_sanity,
        "reload_status": reload_status
    }

if __name__ == "__main__":
    evaluate_anchored_center_model()
