"""
SHAKTI AI — Anchored Cyclone Center Detection Model Training Script
===================================================================
Module: backend.scripts.train_anchored_center_model
Author: SHAKTI AI Core ML Engineering

Trains a multi-modal 4-channel ResNet18 model fusing satellite imagery with
prior kinematic state [lat_t-1, lon_t-1, dt] to predict the local displacement vector
[delta_lat, delta_lon]. Saves candidate checkpoint to anchored_best_candidate.pt.
"""

import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import sys
import json
import time
import argparse
import random
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.ml.center_detection import AnchoredCenterDetector
from scripts.center_dataset import AnchoredCycloneCenterDataset, resolve_dataset_paths

def set_seed(seed: int = 42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    else:
        num_cores = os.cpu_count() or 4
        torch.set_num_threads(min(8, num_cores))

def parse_args():
    parser = argparse.ArgumentParser(description="Train SHAKTI AI Anchored 4-Channel Center Detector")
    parser.add_argument("--epochs", type=int, default=3, help="Number of training epochs")
    parser.add_argument("--batch-size", type=int, default=32, help="Batch size for training/validation")
    parser.add_argument("--lr", type=float, default=1e-4, help="Learning rate for AdamW optimizer")
    parser.add_argument("--weight-decay", type=float, default=1e-4, help="Weight decay for AdamW optimizer")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    parser.add_argument("--num-workers", type=int, default=0, help="Number of DataLoader worker processes")
    parser.add_argument(
        "--manifest-path",
        type=str,
        default=os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "processed", "center_detection", "split_manifest.json"),
        help="Path to Phase 4.3 split manifest"
    )
    parser.add_argument(
        "--checkpoint-path",
        type=str,
        default=os.path.join(os.path.dirname(os.path.dirname(__file__)), "models", "center_detector", "anchored_best_candidate.pt"),
        help="Path where candidate checkpoint will be saved"
    )
    parser.add_argument(
        "--history-path",
        type=str,
        default=os.path.join(os.path.dirname(os.path.dirname(__file__)), "models", "center_detector", "anchored_training_history.json"),
        help="Path where training history JSON will be saved"
    )
    parser.add_argument(
        "--max-train-batches",
        type=int,
        default=None,
        help="Optional limit on number of train batches per epoch for benchmarking/quick runs"
    )
    return parser.parse_args()

def train_anchored_center_model():
    args = parse_args()
    set_seed(args.seed)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("=" * 70)
    print("SHAKTI AI — ANCHORED 4-CHANNEL CENTER DETECTOR TRAINING")
    print("=" * 70)
    print(f"Device:            {device}")
    print(f"Random Seed:       {args.seed}")
    print(f"Epochs:            {args.epochs}")
    print(f"Batch Size:        {args.batch_size}")
    print(f"Learning Rate:     {args.lr}")
    print(f"Weight Decay:      {args.weight_decay}")
    print(f"Candidate Target:  {args.checkpoint_path}")
    print(f"Manifest Path:     {args.manifest_path}")
    print("=" * 70)

    # 1. Load Split Manifest
    if not os.path.exists(args.manifest_path):
        raise FileNotFoundError(f"Split manifest not found at: {args.manifest_path}")

    with open(args.manifest_path, "r") as f:
        manifest = json.load(f)

    splits = manifest["splits"]
    train_raw_indices = splits["train"]["sample_indices"]
    val_raw_indices = splits["validation"]["sample_indices"]
    test_raw_indices = splits["test"]["sample_indices"]

    # 2. Strict Programmatic Leakage Verification
    train_set = set(train_raw_indices)
    val_set = set(val_raw_indices)
    test_set = set(test_raw_indices)
    assert len(train_set & val_set) == 0, "FATAL: Overlap between Train and Validation indices!"
    assert len(train_set & test_set) == 0, "FATAL: Overlap between Train and Test indices!"
    assert len(val_set & test_set) == 0, "FATAL: Overlap between Validation and Test indices!"

    train_storms = set(splits["train"]["storm_ids"])
    val_storms = set(splits["validation"]["storm_ids"])
    test_storms = set(splits["test"]["storm_ids"])
    assert len(train_storms & val_storms) == 0, "FATAL: Storm leakage between Train and Validation!"
    assert len(train_storms & test_storms) == 0, "FATAL: Storm leakage between Train and Test!"
    assert len(val_storms & test_storms) == 0, "FATAL: Storm leakage between Validation and Test!"
    print("Phase 4.3 Zero-leakage check: PASSED (0 shared samples, 0 shared storms)")

    # 3. Create Anchored Datasets
    h5_path, npy_path = resolve_dataset_paths()
    print(f"Using Dataset Files:")
    print(f"  H5 Imagery: {h5_path}")
    print(f"  NPY Labels: {npy_path}")

    train_dataset = AnchoredCycloneCenterDataset(h5_path=h5_path, npy_path=npy_path, indices=train_raw_indices, filter_first_obs=True)
    val_dataset = AnchoredCycloneCenterDataset(h5_path=h5_path, npy_path=npy_path, indices=val_raw_indices, filter_first_obs=True)

    print(f"\nAnchored Dataset Partitioning:")
    print(f"  Train:      {len(train_dataset)} anchored samples (Excluded {len(train_dataset.excluded_first_obs_indices)} first observations)")
    print(f"  Validation: {len(val_dataset)} anchored samples (Excluded {len(val_dataset.excluded_first_obs_indices)} first observations)")

    # 4. Verify Previous Observation Safety
    for rec in train_dataset.anchored_records:
        assert rec["storm_id"] in train_storms, "FATAL: Sample storm not in train storms!"
    for rec in val_dataset.anchored_records:
        assert rec["storm_id"] in val_storms, "FATAL: Sample storm not in validation storms!"
    print("Prior-observation boundary check: PASSED (All priors belong strictly to same storm & split)")

    train_loader = DataLoader(
        train_dataset,
        batch_size=args.batch_size,
        shuffle=True,
        num_workers=args.num_workers,
        pin_memory=(device.type == "cuda")
    )
    val_loader = DataLoader(
        val_dataset,
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=args.num_workers,
        pin_memory=(device.type == "cuda")
    )

    # 5. Initialize Model
    detector = AnchoredCenterDetector()
    model = detector.model.to(device)

    # 6. Loss and Optimizer
    try:
        criterion = nn.SmoothL1Loss(beta=0.01)
    except TypeError:
        criterion = nn.SmoothL1Loss()

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=args.lr,
        weight_decay=args.weight_decay
    )

    best_val_loss = float("inf")
    best_epoch = 0
    history = []

    os.makedirs(os.path.dirname(args.checkpoint_path), exist_ok=True)
    os.makedirs(os.path.dirname(args.history_path), exist_ok=True)

    print("\n" + "=" * 70)
    print("TRAINING LOOP INITIATION")
    print("=" * 70)

    start_train_time = time.time()

    for epoch in range(1, args.epochs + 1):
        epoch_start = time.time()

        # --- Training Phase ---
        model.train()
        running_train_loss = 0.0
        train_batches = 0
        total_train_batches = len(train_loader) if not args.max_train_batches else min(len(train_loader), args.max_train_batches)

        for batch_idx, (images, prior_states, delta_targets) in enumerate(train_loader):
            if args.max_train_batches and batch_idx >= args.max_train_batches:
                break

            images = images.to(device, non_blocking=True)
            prior_states = prior_states.to(device, non_blocking=True)
            delta_targets = delta_targets.to(device, non_blocking=True)

            optimizer.zero_grad()
            outputs = model(images, prior_states)
            loss = criterion(outputs, delta_targets)
            loss.backward()
            optimizer.step()

            running_train_loss += loss.item()
            train_batches += 1

            if (batch_idx + 1) % 10 == 0 or (batch_idx + 1) == total_train_batches:
                current_avg = running_train_loss / train_batches
                elapsed_b = time.time() - epoch_start
                sec_per_b = elapsed_b / train_batches
                remain_s = sec_per_b * (total_train_batches - train_batches)
                print(f"  [Epoch {epoch}/{args.epochs}] Batch {batch_idx+1}/{total_train_batches} ({((batch_idx+1)/total_train_batches)*100:.1f}%) - Loss: {current_avg:.6f} - Speed: {sec_per_b:.2f}s/b - ETA: {remain_s/60:.1f}m", flush=True)

        avg_train_loss = running_train_loss / max(1, train_batches)

        # --- Validation Phase ---
        model.eval()
        running_val_loss = 0.0
        val_batches = 0

        with torch.no_grad():
            for images, prior_states, delta_targets in val_loader:
                images = images.to(device, non_blocking=True)
                prior_states = prior_states.to(device, non_blocking=True)
                delta_targets = delta_targets.to(device, non_blocking=True)

                outputs = model(images, prior_states)
                loss = criterion(outputs, delta_targets)
                running_val_loss += loss.item()
                val_batches += 1

        avg_val_loss = running_val_loss / max(1, val_batches)
        epoch_duration = time.time() - epoch_start

        epoch_record = {
            "epoch": epoch,
            "train_loss": round(avg_train_loss, 6),
            "val_loss": round(avg_val_loss, 6),
            "duration_sec": round(epoch_duration, 2)
        }
        history.append(epoch_record)

        print(
            f"Epoch {epoch:2d}/{args.epochs:2d} | "
            f"Train Loss: {avg_train_loss:.6f} | "
            f"Val Loss: {avg_val_loss:.6f} | "
            f"Time: {epoch_duration:.1f}s",
            flush=True
        )

        # --- Candidate Checkpoint Saving ---
        if avg_val_loss < best_val_loss:
            best_val_loss = avg_val_loss
            best_epoch = epoch

            candidate_payload = {
                "architecture": "AnchoredResNet18-4Channel",
                "model_state_dict": model.state_dict(),
                "input_channels": 4,
                "prior_state_dim": 3,
                "fusion_dim": 640,
                "output_dim": 2,
                "target_scaling": {
                    "delta_latitude": "delta_lat / 10.0",
                    "delta_longitude": "wrapped_delta_lon / 10.0"
                },
                "best_val_loss": best_val_loss,
                "best_epoch": best_epoch,
                "seed": args.seed,
                "training_config": {
                    "epochs": args.epochs,
                    "batch_size": args.batch_size,
                    "lr": args.lr,
                    "weight_decay": args.weight_decay,
                    "loss_function": "SmoothL1Loss(beta=0.01)"
                },
                "dataset_provenance": {
                    "manifest_path": args.manifest_path,
                    "train_anchored_samples": len(train_dataset),
                    "val_anchored_samples": len(val_dataset),
                    "train_excluded_first_obs": len(train_dataset.excluded_first_obs_indices),
                    "val_excluded_first_obs": len(val_dataset.excluded_first_obs_indices)
                },
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            }

            torch.save(candidate_payload, args.checkpoint_path)
            print(f"  --> Saved new anchored candidate checkpoint (Val Loss: {best_val_loss:.6f}) to: {args.checkpoint_path}")

    total_training_time = time.time() - start_train_time
    print("=" * 70)
    print(f"Training Complete in {total_training_time/60:.2f} minutes")
    print(f"Best Epoch:    {best_epoch}")
    print(f"Best Val Loss: {best_val_loss:.6f}")
    print(f"Candidate:     {args.checkpoint_path}")
    print("=" * 70)

    # Save training history
    with open(args.history_path, "w") as f:
        json.dump({
            "model_name": "AnchoredCenterDetector-ResNet18-4Ch",
            "best_epoch": best_epoch,
            "best_val_loss": best_val_loss,
            "total_time_sec": round(total_training_time, 2),
            "history": history
        }, f, indent=2)
    print(f"Saved training history to: {args.history_path}")

    train_dataset.close()
    val_dataset.close()

if __name__ == "__main__":
    import traceback
    try:
        train_anchored_center_model()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
