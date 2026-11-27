"""
SHAKTI AI — Cyclone Center Dataset Verification Script
======================================================
Module: backend.scripts.verify_center_dataset
Author: SHAKTI AI Core ML Engineering

Performs end-to-end integrity checks on the satellite imagery dataset,
labels, split manifest, and PyTorch Dataset loader.
"""

import os
import sys
import json
import h5py
import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from scripts.center_dataset import CycloneCenterDataset, resolve_dataset_paths

def verify_center_dataset():
    print("=" * 70)
    print("SHAKTI AI — CENTER DETECTION DATASET INTEGRITY VERIFICATION")
    print("=" * 70)
    
    # 1. Resolve paths
    h5_path, npy_path = resolve_dataset_paths()
    manifest_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "data", "processed", "center_detection", "split_manifest.json"
    )
    
    print(f"[CHECK 1] HDF5 File: {h5_path}")
    h5_exists = os.path.exists(h5_path)
    print(f"          Status: {'FOUND' if h5_exists else 'NOT FOUND'}")
    
    print(f"[CHECK 2] Labels NPY File: {npy_path}")
    npy_exists = os.path.exists(npy_path)
    print(f"          Status: {'FOUND' if npy_exists else 'NOT FOUND'}")
    
    print(f"[CHECK 3] Split Manifest: {manifest_path}")
    manifest_exists = os.path.exists(manifest_path)
    print(f"          Status: {'FOUND' if manifest_exists else 'NOT FOUND'}")
    
    if not (h5_exists and npy_exists and manifest_exists):
        print("\nERROR: Required dataset or manifest files are missing.")
        return False
        
    # 2. Inspect HDF5 and NPY Structure
    with h5py.File(h5_path, "r") as f:
        keys = list(f.keys())
        has_images_key = "Images" in keys
        print(f"[CHECK 4] HDF5 'Images' Key Present: {has_images_key} (Keys: {keys})")
        assert has_images_key, "Key 'Images' missing from HDF5 file"
        
        dset = f["Images"]
        img_shape = dset.shape
        img_count = img_shape[0]
        sample_shape = img_shape[1:]
        print(f"[CHECK 5] Images Shape: {img_shape} (Sample: {sample_shape})")
        assert sample_shape == (128, 128, 4), f"Unexpected sample shape: {sample_shape}"
        
    labels = np.load(npy_path, allow_pickle=True)
    lbl_count = len(labels)
    print(f"[CHECK 6] Image Count == Label Count: {img_count == lbl_count} (Images: {img_count}, Labels: {lbl_count})")
    assert img_count == lbl_count, "Image and label counts do not match!"
    
    # 3. Verify Coordinates & Timestamps
    longitudes = labels[:, 2].astype(float)
    latitudes = labels[:, 3].astype(float)
    timestamps = labels[:, 4]
    
    valid_lats = np.all((latitudes >= -90.0) & (latitudes <= 90.0))
    valid_lons = np.all((longitudes >= -180.0) & (longitudes <= 180.0))
    print(f"[CHECK 7] Latitude Range Valid ([-90, 90]): {valid_lats} (Min: {latitudes.min():.2f}, Max: {latitudes.max():.2f})")
    print(f"[CHECK 8] Longitude Range Valid ([-180, 180]): {valid_lons} (Min: {longitudes.min():.2f}, Max: {longitudes.max():.2f})")
    assert valid_lats and valid_lons, "Geographic coordinate values out of physical bounds!"
    
    # Check timestamp parse
    ts_lengths = [len(str(t).strip()) for t in timestamps[:100]]
    valid_ts = all(l == 10 for l in ts_lengths)
    print(f"[CHECK 9] Timestamps Parse Correctly (YYYYMMDDHH): {valid_ts}")
    assert valid_ts, "Timestamps have unexpected format!"
    
    # 4. Verify Split Manifest Integrity
    with open(manifest_path, "r") as f:
        manifest = json.load(f)
        
    splits = manifest["splits"]
    train_idx = set(splits["train"]["sample_indices"])
    val_idx = set(splits["validation"]["sample_indices"])
    test_idx = set(splits["test"]["sample_indices"])
    
    train_storms = set(splits["train"]["storm_ids"])
    val_storms = set(splits["validation"]["storm_ids"])
    test_storms = set(splits["test"]["storm_ids"])
    
    total_split_samples = len(train_idx) + len(val_idx) + len(test_idx)
    all_indices = train_idx | val_idx | test_idx
    
    print(f"[CHECK 10] Split Counts: Train={len(train_idx)}, Val={len(val_idx)}, Test={len(test_idx)} (Total: {total_split_samples})")
    print(f"[CHECK 11] Every Sample Appears Exactly Once: {len(all_indices) == img_count == total_split_samples}")
    assert len(all_indices) == img_count, "Missing or extra sample indices in manifest!"
    
    # Check index duplicates
    dup_tv = len(train_idx & val_idx)
    dup_tt = len(train_idx & test_idx)
    dup_vt = len(val_idx & test_idx)
    print(f"[CHECK 12] Duplicate Indices Across Splits: {dup_tv + dup_tt + dup_vt} (Train-Val: {dup_tv}, Train-Test: {dup_tt}, Val-Test: {dup_vt})")
    assert dup_tv == 0 and dup_tt == 0 and dup_vt == 0, "Duplicate sample indices detected!"
    
    # Check storm leakage
    leak_tv = len(train_storms & val_storms)
    leak_tt = len(train_storms & test_storms)
    leak_vt = len(val_storms & test_storms)
    print(f"[CHECK 13] Storm ID Leakage Across Splits: {leak_tv + leak_tt + leak_vt} (Train-Val: {leak_tv}, Train-Test: {leak_tt}, Val-Test: {leak_vt})")
    assert leak_tv == 0 and leak_tt == 0 and leak_vt == 0, "Storm ID leakage detected across splits!"
    
    # 5. Test PyTorch Dataset Loader (Load 3 samples: 1 from Train, 1 from Val, 1 from Test)
    print("\n" + "=" * 70)
    print("PYTORCH DATASET LOADER SAMPLING TEST")
    print("=" * 70)
    
    train_ds = CycloneCenterDataset(h5_path=h5_path, npy_path=npy_path, indices=splits["train"]["sample_indices"])
    val_ds = CycloneCenterDataset(h5_path=h5_path, npy_path=npy_path, indices=splits["validation"]["sample_indices"])
    test_ds = CycloneCenterDataset(h5_path=h5_path, npy_path=npy_path, indices=splits["test"]["sample_indices"])
    
    test_cases = [
        ("TRAIN", train_ds, 0),
        ("VALIDATION", val_ds, 0),
        ("TEST", test_ds, 0)
    ]
    
    for split_name, ds, sample_i in test_cases:
        img_tensor, target = ds[sample_i]
        meta = ds.get_metadata(sample_i)
        
        orig_lat = meta["latitude"]
        orig_lon = meta["longitude"]
        norm_lat = target[0].item()
        norm_lon = target[1].item()
        
        print(f"\n--- Split: {split_name} (Sample Index: {meta['dataset_index']}) ---")
        print(f"  Storm ID:           {meta['storm_id']} (Basin: {meta['basin']})")
        print(f"  Timestamp:          {meta['timestamp']}")
        print(f"  Original Lat/Lon:   {orig_lat:+.2f}°N, {orig_lon:+.2f}°E")
        print(f"  Normalized Target:  [{norm_lat:+.4f}, {norm_lon:+.4f}] (Lat/90, Lon/180)")
        print(f"  Tensor Shape:       {tuple(img_tensor.shape)} (Channels: {img_tensor.shape[0]})")
        print(f"  Tensor Dtype:       {img_tensor.dtype}")
        print(f"  Tensor Min/Max:     min={img_tensor.min().item():.4f}, max={img_tensor.max().item():.4f}")
        print(f"  Wind / Pressure:    {meta['wind_kt']} kt, {meta['pressure_hpa']} hPa")
        
        assert img_tensor.shape == (4, 128, 128), "Invalid tensor shape"
        assert img_tensor.min() >= 0.0 and img_tensor.max() <= 1.0, "Tensor values not in [0, 1]"
        assert not torch.isnan(img_tensor).any(), "Tensor contains NaN!"
        assert not torch.isinf(img_tensor).any(), "Tensor contains Inf!"

    train_ds.close()
    val_ds.close()
    test_ds.close()

    print("\n" + "=" * 70)
    print("ALL INTEGRITY AND LOADER TESTS PASSED SUCCESSFULLY!")
    print("=" * 70)
    return True

if __name__ == "__main__":
    success = verify_center_dataset()
    sys.exit(0 if success else 1)
