"""
SHAKTI AI — Anchored Cyclone Center Model Robustness & Sensitivity Audit
========================================================================
Module: backend.scripts.audit_anchored_center_robustness
Author: SHAKTI AI Core ML Engineering

Phase 4.6A Robustness Audit:
Systematically tests the sensitivity of the trained AnchoredCenterDetector
(anchored_best_candidate.pt) to geographic anchor errors in the preceding
observation [lat_{t-1}, lon_{t-1}].

Evaluates deterministic perturbations (+/-0.1 deg, +/-0.25 deg, +/-0.5 deg, +/-1.0 deg)
across all 6 directional combinations, computes Haversine degradation, time-gap
stratification, physical movement sanity checks, and outputs structured JSON and CSV reports.
"""

import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import sys
import json
import csv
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
    """Calculates great-circle distance between two points on Earth in km using Haversine formula."""
    R = 6371.0  # Earth radius in km
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)

    diff_lon = wrap_longitude(lon2 - lon1)
    delta_lambda = math.radians(diff_lon)

    a = math.sin(delta_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * (math.sin(delta_lambda / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(max(0.0, min(1.0, a))), math.sqrt(max(0.0, min(1.0, 1.0 - a))))
    return R * c


def run_robustness_audit():
    base_dir = os.path.dirname(os.path.dirname(__file__))
    checkpoint_path = os.path.join(base_dir, "models", "center_detector", "anchored_best_candidate.pt")
    manifest_path = os.path.join(base_dir, "data", "processed", "center_detection", "split_manifest.json")
    best_pt_path = os.path.join(base_dir, "models", "center_detector", "best.pt")
    best_candidate_pt_path = os.path.join(base_dir, "models", "center_detector", "best_candidate.pt")

    print("=" * 78, flush=True)
    print("SHAKTI AI — PHASE 4.6A ANCHORED CENTER MODEL ROBUSTNESS AUDIT", flush=True)
    print("=" * 78, flush=True)

    # 1. Checkpoint & Integrity Verification
    if not os.path.exists(checkpoint_path):
        raise FileNotFoundError(f"Candidate checkpoint not found at: {checkpoint_path}")

    anchored_size = os.path.getsize(checkpoint_path)
    best_size = os.path.getsize(best_pt_path) if os.path.exists(best_pt_path) else None
    best_cand_size = os.path.getsize(best_candidate_pt_path) if os.path.exists(best_candidate_pt_path) else None

    print(f"Candidate Checkpoint: {checkpoint_path} ({anchored_size:,} bytes)", flush=True)
    print(f"Production Checkpoint: {best_pt_path} ({best_size:,} bytes if present)", flush=True)
    print(f"Phase 4.4 Checkpoint:  {best_candidate_pt_path} ({best_cand_size:,} bytes if present)", flush=True)

    # 2. Load Manifest & Dataset
    with open(manifest_path, "r") as f:
        manifest = json.load(f)

    test_raw_indices = manifest["splits"]["test"]["sample_indices"]
    test_storms = set(manifest["splits"]["test"]["storm_ids"])

    h5_path, npy_path = resolve_dataset_paths()
    test_dataset = AnchoredCycloneCenterDataset(
        h5_path=h5_path,
        npy_path=npy_path,
        indices=test_raw_indices,
        filter_first_obs=True
    )

    num_samples = len(test_dataset)
    print(f"\nLoaded Test Split: {num_samples} anchored samples ({len(test_dataset.excluded_first_obs_indices)} excluded first obs)", flush=True)

    # Leakage check
    for rec in test_dataset.anchored_records:
        assert rec["storm_id"] in test_storms, f"Leakage: {rec['storm_id']} not in test split!"
    print("Zero Cross-Split Leakage: VERIFIED (PASS)", flush=True)

    # 3. Load Anchored Model
    detector = AnchoredCenterDetector()
    loaded_ok = detector.load(checkpoint_path)
    if not loaded_ok:
        raise RuntimeError(f"Failed to load checkpoint: {detector.load_error}")
    model = detector.model
    device = detector.device
    model.eval()

    # Pre-compute ground truth metadata
    sample_metas = [test_dataset.get_metadata(i) for i in range(num_samples)]
    true_lats = np.array([m["current_latitude"] for m in sample_metas], dtype=np.float64)
    true_lons = np.array([m["current_longitude"] for m in sample_metas], dtype=np.float64)
    prev_lats = np.array([m["previous_latitude"] for m in sample_metas], dtype=np.float64)
    prev_lons = np.array([m["previous_longitude"] for m in sample_metas], dtype=np.float64)
    delta_times = np.array([m["delta_time_hours"] for m in sample_metas], dtype=np.float64)

    # 4. High-Throughput Precomputation: Extract Visual Features (512-dim) in a Single Pass
    print("\nExtracting visual backbone representations (512-dim) for all test samples...", flush=True)
    batch_size = 64
    test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False)

    visual_features_list = []
    with torch.no_grad():
        for batch_i, (images, _, _) in enumerate(test_loader):
            images = images.to(device)
            x = model.conv1(images)
            x = model.bn1(x)
            x = model.relu(x)
            x = model.maxpool(x)
            x = model.layer1(x)
            x = model.layer2(x)
            x = model.layer3(x)
            x = model.layer4(x)
            x = model.avgpool(x)
            v_feat = torch.flatten(x, 1)  # (B, 512)
            visual_features_list.append(v_feat.cpu())
            if (batch_i + 1) % 10 == 0 or (batch_i + 1) == len(test_loader):
                print(f"  Visual feature extraction batch {batch_i + 1}/{len(test_loader)} complete", flush=True)

    test_dataset.close()
    all_visual_features = torch.cat(visual_features_list, dim=0).to(device) # Shape: (2168, 512)
    print(f"Cached all visual features: shape {all_visual_features.shape} on {device}", flush=True)

    # 5. Define Perturbation Configurations
    magnitudes = [0.1, 0.25, 0.5, 1.0]
    # Directions: (d_lat, d_lon) multipliers
    directions = [
        {"name": "+lat", "d_lat": 1.0, "d_lon": 0.0},
        {"name": "-lat", "d_lat": -1.0, "d_lon": 0.0},
        {"name": "+lon", "d_lat": 0.0, "d_lon": 1.0},
        {"name": "-lon", "d_lat": 0.0, "d_lon": -1.0},
        {"name": "+lat_+lon", "d_lat": 1.0, "d_lon": 1.0},
        {"name": "-lat_-lon", "d_lat": -1.0, "d_lon": -1.0},
    ]

    experiments = [{"exp_id": "baseline", "mag": 0.0, "dir_name": "exact_anchor", "d_lat": 0.0, "d_lon": 0.0}]
    for mag in magnitudes:
        for d in directions:
            exp_id = f"mag_{mag:g}deg_{d['name']}"
            experiments.append({
                "exp_id": exp_id,
                "mag": mag,
                "dir_name": d["name"],
                "d_lat": mag * d["d_lat"],
                "d_lon": mag * d["d_lon"]
            })

    print(f"Total Experiment Configurations: {len(experiments)} (1 Baseline + {len(experiments)-1} Perturbed Variations)", flush=True)

    # Time-gap buckets
    time_buckets = [
        {"name": "dt <= 3 hours", "filter": lambda dt: dt <= 3.0},
        {"name": "3 < dt <= 6 hours", "filter": lambda dt: 3.0 < dt <= 6.0},
        {"name": "6 < dt <= 12 hours", "filter": lambda dt: 6.0 < dt <= 12.0},
        {"name": "12 < dt <= 24 hours", "filter": lambda dt: 12.0 < dt <= 24.0},
        {"name": "dt > 24 hours", "filter": lambda dt: dt > 24.0}
    ]

    # Precompute approx km scale of perturbations across the test sample locations
    pert_scales_km = {}
    for mag in magnitudes:
        scales = []
        for i in range(num_samples):
            d_lat_km = haversine_distance(prev_lats[i], prev_lons[i], prev_lats[i] + mag, prev_lons[i])
            d_lon_km = haversine_distance(prev_lats[i], prev_lons[i], prev_lats[i], wrap_longitude(prev_lons[i] + mag))
            d_diag_km = haversine_distance(prev_lats[i], prev_lons[i], prev_lats[i] + mag, wrap_longitude(prev_lons[i] + mag))
            scales.append({"lat_km": d_lat_km, "lon_km": d_lon_km, "diag_km": d_diag_km})
        pert_scales_km[str(mag)] = {
            "mean_lat_dist_km": round(float(np.mean([s["lat_km"] for s in scales])), 2),
            "mean_lon_dist_km": round(float(np.mean([s["lon_km"] for s in scales])), 2),
            "mean_diag_dist_km": round(float(np.mean([s["diag_km"] for s in scales])), 2)
        }

    # Execute all experiments
    print("\nExecuting evaluation matrix...", flush=True)
    exp_results = {}
    csv_rows = []
    baseline_errors = None

    for exp_idx, exp in enumerate(experiments):
        exp_id = exp["exp_id"]
        p_d_lat_shift = exp["d_lat"]
        p_d_lon_shift = exp["d_lon"]

        # Perturb previous coordinates
        pert_prev_lats = prev_lats + p_d_lat_shift
        pert_prev_lats = np.clip(pert_prev_lats, -90.0, 90.0)
        pert_prev_lons = np.array([wrap_longitude(lon + p_d_lon_shift) for lon in prev_lons], dtype=np.float64)

        # Prior tensor for all samples: (2168, 3)
        prior_np = np.column_stack([
            pert_prev_lats / 90.0,
            pert_prev_lons / 180.0,
            delta_times / 24.0
        ]).astype(np.float32)
        prior_tensor = torch.from_numpy(prior_np).to(device)

        with torch.no_grad():
            prior_feat = model.prior_fc(prior_tensor) # (2168, 128)
            fused = torch.cat([all_visual_features, prior_feat], dim=1) # (2168, 640)
            out = model.head(fused) # (2168, 2)
            all_pred_d_lats = (out[:, 0] * 10.0).cpu().numpy().astype(np.float64)
            all_pred_d_lons = (out[:, 1] * 10.0).cpu().numpy().astype(np.float64)

        # Reconstruct predicted current center
        reconstructed_lats = pert_prev_lats + all_pred_d_lats
        reconstructed_lons_raw = pert_prev_lons + all_pred_d_lons

        lon_outside_count = int(np.sum((reconstructed_lons_raw < -180.0) | (reconstructed_lons_raw > 180.0)))
        reconstructed_lons = np.array([wrap_longitude(l) for l in reconstructed_lons_raw], dtype=np.float64)
        reconstructed_lats = np.clip(reconstructed_lats, -90.0, 90.0)

        nan_inf_count = int(np.sum(np.isnan(all_pred_d_lats) | np.isnan(all_pred_d_lons) | np.isinf(all_pred_d_lats) | np.isinf(all_pred_d_lons)))

        # Compute Haversine distances
        haversine_errs = np.zeros(num_samples, dtype=np.float64)
        lat_errs = np.abs(true_lats - reconstructed_lats)
        lon_errs = np.array([abs(compute_wrapped_delta_lon(true_lons[i], reconstructed_lons[i])) for i in range(num_samples)], dtype=np.float64)
        pred_movements = np.zeros(num_samples, dtype=np.float64)
        actual_movements = np.zeros(num_samples, dtype=np.float64)

        for i in range(num_samples):
            haversine_errs[i] = haversine_distance(true_lats[i], true_lons[i], reconstructed_lats[i], reconstructed_lons[i])
            pred_movements[i] = haversine_distance(pert_prev_lats[i], pert_prev_lons[i], reconstructed_lats[i], reconstructed_lons[i])
            actual_movements[i] = haversine_distance(prev_lats[i], prev_lons[i], true_lats[i], true_lons[i])

        if exp_id == "baseline":
            baseline_errors = haversine_errs.copy()

        # Overall summary stats
        mean_h = float(np.mean(haversine_errs))
        median_h = float(np.median(haversine_errs))
        p25_h = float(np.percentile(haversine_errs, 25))
        p75_h = float(np.percentile(haversine_errs, 75))
        min_h = float(np.min(haversine_errs))
        max_h = float(np.max(haversine_errs))
        mean_lat_mae = float(np.mean(lat_errs))
        mean_lon_mae = float(np.mean(lon_errs))

        # Degradation vs baseline
        delta_err_km = haversine_errs - baseline_errors
        mean_delta_km = float(np.mean(delta_err_km))
        median_delta_km = float(np.median(delta_err_km))

        rel_degradation_pct = ((haversine_errs - baseline_errors) / np.maximum(baseline_errors, 1e-6)) * 100.0
        mean_rel_deg_pct = float(np.mean(rel_degradation_pct))
        median_rel_deg_pct = float(np.median(rel_degradation_pct))

        # Time-gap stratified results
        stratified = {}
        for b in time_buckets:
            mask = np.array([b["filter"](dt) for dt in delta_times])
            count = int(np.sum(mask))
            if count > 0:
                b_errs = haversine_errs[mask]
                b_base = baseline_errors[mask]
                b_mean = float(np.mean(b_errs))
                b_med = float(np.median(b_errs))
                b_delta_mean = float(np.mean(b_errs - b_base))
                b_delta_med = float(np.median(b_errs - b_base))
                b_rel_deg_mean = float(np.mean(((b_errs - b_base) / np.maximum(b_base, 1e-6)) * 100.0))
                stratified[b["name"]] = {
                    "sample_count": count,
                    "mean_error_km": round(b_mean, 2),
                    "median_error_km": round(b_med, 2),
                    "mean_delta_km": round(b_delta_mean, 2),
                    "median_delta_km": round(b_delta_med, 2),
                    "mean_rel_degradation_pct": round(b_rel_deg_mean, 2)
                }
            else:
                stratified[b["name"]] = {
                    "sample_count": 0,
                    "mean_error_km": 0.0,
                    "median_error_km": 0.0,
                    "mean_delta_km": 0.0,
                    "median_delta_km": 0.0,
                    "mean_rel_degradation_pct": 0.0
                }

        exp_results[exp_id] = {
            "exp_id": exp_id,
            "magnitude_deg": exp["mag"],
            "direction": exp["dir_name"],
            "perturbation_d_lat": exp["d_lat"],
            "perturbation_d_lon": exp["d_lon"],
            "overall": {
                "mean_error_km": round(mean_h, 2),
                "median_error_km": round(median_h, 2),
                "p25_error_km": round(p25_h, 2),
                "p75_error_km": round(p75_h, 2),
                "min_error_km": round(min_h, 2),
                "max_error_km": round(max_h, 2),
                "lat_mae_deg": round(mean_lat_mae, 4),
                "lon_mae_deg": round(mean_lon_mae, 4),
                "mean_delta_km": round(mean_delta_km, 2),
                "median_delta_km": round(median_delta_km, 2),
                "mean_rel_degradation_pct": round(mean_rel_deg_pct, 2),
                "median_rel_degradation_pct": round(median_rel_deg_pct, 2)
            },
            "time_gap_stratified": stratified,
            "sanity": {
                "mean_pred_movement_km": round(float(np.mean(pred_movements)), 2),
                "median_pred_movement_km": round(float(np.median(pred_movements)), 2),
                "nan_inf_count": nan_inf_count,
                "raw_lon_outside_count": lon_outside_count
            },
            "_reconstructed_lats": reconstructed_lats,
            "_reconstructed_lons": reconstructed_lons,
            "_haversine_errs": haversine_errs,
            "_pert_prev_lats": pert_prev_lats,
            "_pert_prev_lons": pert_prev_lons
        }

        csv_rows.append({
            "exp_id": exp_id,
            "magnitude_deg": exp["mag"],
            "direction": exp["dir_name"],
            "sample_count": num_samples,
            "mean_error_km": round(mean_h, 2),
            "median_error_km": round(median_h, 2),
            "p25_km": round(p25_h, 2),
            "p75_km": round(p75_h, 2),
            "lat_mae_deg": round(mean_lat_mae, 4),
            "lon_mae_deg": round(mean_lon_mae, 4),
            "mean_delta_km": round(mean_delta_km, 2),
            "median_delta_km": round(median_delta_km, 2),
            "mean_rel_deg_pct": round(mean_rel_deg_pct, 2),
            "median_rel_deg_pct": round(median_rel_deg_pct, 2),
            "dt_le_3h_mean_km": round(stratified["dt <= 3 hours"]["mean_error_km"], 2),
            "dt_le_3h_med_km": round(stratified["dt <= 3 hours"]["median_error_km"], 2),
            "dt_12_24h_mean_km": round(stratified["12 < dt <= 24 hours"]["mean_error_km"], 2),
            "dt_gt_24h_mean_km": round(stratified["dt > 24 hours"]["mean_error_km"], 2),
        })

        print(f"  [{exp_idx+1:2d}/{len(experiments)}] {exp_id:<24} | MDE: {mean_h:7.2f} km | Median: {median_h:7.2f} km | Delta: {mean_delta_km:+6.2f} km ({mean_rel_deg_pct:+6.1f}%)", flush=True)

    # 6. Extract 10 Representative Qualitative Test Cases
    sample_indices = np.linspace(0, num_samples - 1, 10, dtype=int)
    qualitative_samples = []

    for s_idx in sample_indices:
        meta = sample_metas[s_idx]
        t_lat = true_lats[s_idx]
        t_lon = true_lons[s_idx]
        p_lat = prev_lats[s_idx]
        p_lon = prev_lons[s_idx]
        dt = delta_times[s_idx]

        base_res = exp_results["baseline"]
        base_pred_lat = base_res["_reconstructed_lats"][s_idx]
        base_pred_lon = base_res["_reconstructed_lons"][s_idx]
        base_err = base_res["_haversine_errs"][s_idx]

        pert_profiles = {}
        for mag in magnitudes:
            exp_key = f"mag_{mag:g}deg_+lat_+lon"
            p_res = exp_results[exp_key]
            p_prev_lat = p_res["_pert_prev_lats"][s_idx]
            p_prev_lon = p_res["_pert_prev_lons"][s_idx]
            p_pred_lat = p_res["_reconstructed_lats"][s_idx]
            p_pred_lon = p_res["_reconstructed_lons"][s_idx]
            p_err = p_res["_haversine_errs"][s_idx]
            pert_profiles[f"{mag}deg"] = {
                "perturbed_prev_lat": round(float(p_prev_lat), 4),
                "perturbed_prev_lon": round(float(p_prev_lon), 4),
                "pred_curr_lat": round(float(p_pred_lat), 4),
                "pred_curr_lon": round(float(p_pred_lon), 4),
                "error_km": round(float(p_err), 2),
                "error_increase_km": round(float(p_err - base_err), 2),
                "rel_degradation_pct": round(float(((p_err - base_err) / max(base_err, 1e-6)) * 100.0), 2)
            }

        qualitative_samples.append({
            "test_sample_index": int(s_idx),
            "dataset_index": int(meta["dataset_index"]),
            "storm_id": str(meta["storm_id"]),
            "current_timestamp": str(meta["current_timestamp"]),
            "previous_timestamp": str(meta["previous_timestamp"]),
            "delta_time_hours": float(dt),
            "true_previous_lat": float(p_lat),
            "true_previous_lon": float(p_lon),
            "true_current_lat": float(t_lat),
            "true_current_lon": float(t_lon),
            "baseline_pred_lat": round(float(base_pred_lat), 4),
            "baseline_pred_lon": round(float(base_pred_lon), 4),
            "baseline_error_km": round(float(base_err), 2),
            "perturbations_diag": pert_profiles
        })

    # Clean internal array buffers before JSON serialization
    clean_exp_results = {}
    for k, v in exp_results.items():
        v_clean = {k2: v2 for k2, v2 in v.items() if not k2.startswith("_")}
        clean_exp_results[k] = v_clean

    # 7. Summarize Aggregated Robustness Across Magnitudes
    magnitude_summary = {}
    for mag in magnitudes:
        mag_exps = [v for k, v in exp_results.items() if v["magnitude_deg"] == mag]
        mag_mdes = [e["overall"]["mean_error_km"] for e in mag_exps]
        mag_medians = [e["overall"]["median_error_km"] for e in mag_exps]
        mag_deltas = [e["overall"]["mean_delta_km"] for e in mag_exps]
        mag_rel_degs = [e["overall"]["mean_rel_degradation_pct"] for e in mag_exps]

        magnitude_summary[f"{mag}deg"] = {
            "tested_directions_count": len(mag_exps),
            "average_mde_km": round(float(np.mean(mag_mdes)), 2),
            "min_mde_km": round(float(np.min(mag_mdes)), 2),
            "max_mde_km": round(float(np.max(mag_mdes)), 2),
            "average_median_km": round(float(np.mean(mag_medians)), 2),
            "average_delta_increase_km": round(float(np.mean(mag_deltas)), 2),
            "average_rel_degradation_pct": round(float(np.mean(mag_rel_degs)), 2),
            "approx_geographic_scale": pert_scales_km[str(mag)]
        }

    # 8. Save JSON and CSV Outputs
    audit_json_path = os.path.join(base_dir, "models", "center_detector", "anchored_robustness_audit.json")
    audit_csv_path = os.path.join(base_dir, "models", "center_detector", "anchored_robustness_summary.csv")

    output_payload = {
        "audit_name": "Phase 4.6A Anchored Center Model Robustness & Sensitivity Audit",
        "checkpoint_evaluated": checkpoint_path,
        "checkpoint_bytes": anchored_size,
        "total_test_samples": num_samples,
        "baseline_metrics": clean_exp_results["baseline"],
        "magnitude_aggregated_summary": magnitude_summary,
        "geographic_perturbation_scales": pert_scales_km,
        "all_experiment_configurations": clean_exp_results,
        "qualitative_test_samples": qualitative_samples
    }

    with open(audit_json_path, "w") as f:
        json.dump(output_payload, f, indent=2)
    print(f"\nSaved structured audit JSON: {audit_json_path}", flush=True)

    # Write CSV Summary
    if csv_rows:
        fieldnames = list(csv_rows[0].keys())
        with open(audit_csv_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(csv_rows)
        print(f"Saved summary CSV:           {audit_csv_path}", flush=True)

    print("=" * 78, flush=True)
    print("PHASE 4.6A AUDIT EXECUTION COMPLETE", flush=True)
    print("=" * 78, flush=True)

    return output_payload


if __name__ == "__main__":
    run_robustness_audit()
