"""
SHAKTI AI — Cyclone Center Detection Dataset Loader
===================================================
Module: backend.scripts.center_dataset
Author: SHAKTI AI Core ML Engineering

Implements a lazy, memory-efficient PyTorch Dataset for loading multi-spectral
satellite imagery (IR, WV, VIS, PMW) and ground-truth cyclone center coordinates.
"""

import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import h5py
import numpy as np
import torch
from torch.utils.data import Dataset
from typing import Optional, List, Tuple, Dict, Any, Union

# Standard paths within SHAKTI data structure with fallback to verified external path
DEFAULT_SHAKTI_H5_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "data", "raw", "center_detection", "Cyclone_Images.h5"
)
DEFAULT_SHAKTI_NPY_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "data", "raw", "center_detection", "Cyclone_Labels.npy"
)
FALLBACK_EXTERNAL_H5_PATH = r"c:\Users\HP\Desktop\SIH2026\data\Cyclone_Images.h5"
FALLBACK_EXTERNAL_NPY_PATH = r"c:\Users\HP\Desktop\SIH2026\data\Cyclone_Labels h5.npy"


def resolve_dataset_paths(
    h5_path: Optional[str] = None,
    npy_path: Optional[str] = None
) -> Tuple[str, str]:
    """
    Resolves HDF5 and NPY filepaths prioritizing SHAKTI data repository
    and falling back to the external verified dataset location.
    """
    resolved_h5 = h5_path or (DEFAULT_SHAKTI_H5_PATH if os.path.exists(DEFAULT_SHAKTI_H5_PATH) else FALLBACK_EXTERNAL_H5_PATH)
    resolved_npy = npy_path or (DEFAULT_SHAKTI_NPY_PATH if os.path.exists(DEFAULT_SHAKTI_NPY_PATH) else FALLBACK_EXTERNAL_NPY_PATH)
    return resolved_h5, resolved_npy


class CycloneCenterDataset(Dataset):
    """
    PyTorch Dataset for Cyclone Center Detection.
    
    Data Schema:
        - Image Shape: (4, 128, 128) float32 in range [0.0, 1.0]
        - Channels: [0: IR, 1: WV, 2: VIS, 3: PMW]
        - Target Vector: [latitude_norm, longitude_norm]
            - latitude_norm = latitude / 90.0   (range [-1.0, 1.0])
            - longitude_norm = longitude / 180.0 (range [-1.0, 1.0])
    """

    def __init__(
        self,
        h5_path: Optional[str] = None,
        npy_path: Optional[str] = None,
        indices: Optional[Union[List[int], np.ndarray]] = None,
        transform: Optional[Any] = None,
        h5_key: str = "Images"
    ):
        super().__init__()
        self.h5_path, self.npy_path = resolve_dataset_paths(h5_path, npy_path)
        self.h5_key = h5_key
        self.transform = transform
        
        if not os.path.exists(self.npy_path):
            raise FileNotFoundError(f"Labels NPY file not found at: {self.npy_path}")
            
        # Load labels into memory (small: ~1.7 MB for 21,076 samples)
        self.labels = np.load(self.npy_path, allow_pickle=True)
        
        # Sub-split index mapping
        if indices is not None:
            self.indices = np.array(indices, dtype=np.int64)
        else:
            self.indices = np.arange(len(self.labels), dtype=np.int64)
            
        # HDF5 file handle (lazy initialized per worker/thread for multiprocessing safety)
        self._h5_file = None
        self._dataset = None

    def _init_h5_handle(self):
        """Initializes HDF5 handle in worker process if not already open."""
        if self._h5_file is None:
            if not os.path.exists(self.h5_path):
                raise FileNotFoundError(f"HDF5 image file not found at: {self.h5_path}")
            self._h5_file = h5py.File(self.h5_path, "r")
            if self.h5_key not in self._h5_file:
                raise KeyError(f"Key '{self.h5_key}' not found in HDF5 file. Available keys: {list(self._h5_file.keys())}")
            self._dataset = self._h5_file[self.h5_key]

    def __len__(self) -> int:
        return len(self.indices)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor]:
        self._init_h5_handle()
        
        real_idx = int(self.indices[idx])
        
        # 1. Read raw image (shape: 128, 128, 4)
        raw_img = self._dataset[real_idx]
        
        # 2. Safe NaN / Inf cleaning
        # Channel 3 (PMW) contains intermittent NaNs/Infs during non-overpass intervals
        clean_img = np.nan_to_num(raw_img, nan=0.0, posinf=255.0, neginf=0.0)
        
        # 3. Permute dimensions: (H, W, C) -> (C, H, W)
        tensor_img = torch.from_numpy(clean_img).permute(2, 0, 1).float()
        
        # 4. Scale [0, 255] to [0.0, 1.0]
        tensor_img = torch.clamp(tensor_img / 255.0, 0.0, 1.0)
        
        if self.transform is not None:
            tensor_img = self.transform(tensor_img)
            
        # 5. Extract and normalize target coordinates
        # Column mapping: 0=basin, 1=storm_id, 2=lon, 3=lat, 4=timestamp, 5=wind, 6=flag, 7=pres
        lon_deg = float(self.labels[real_idx, 2])
        lat_deg = float(self.labels[real_idx, 3])
        
        lat_norm = lat_deg / 90.0
        lon_norm = lon_deg / 180.0
        
        target = torch.tensor([lat_norm, lon_norm], dtype=torch.float32)
        
        return tensor_img, target

    def get_metadata(self, idx: int) -> Dict[str, Any]:
        """
        Retrieves full meteorological and provenance metadata for a given sample.
        """
        real_idx = int(self.indices[idx])
        row = self.labels[real_idx]
        return {
            "dataset_index": real_idx,
            "basin": str(row[0]),
            "storm_id": str(row[1]),
            "longitude": float(row[2]),
            "latitude": float(row[3]),
            "timestamp": str(row[4]).strip(),
            "wind_kt": float(row[5]),
            "pressure_hpa": float(row[7])
        }

    def close(self):
        """Closes the underlying HDF5 file handle."""
        if self._h5_file is not None:
            self._h5_file.close()
            self._h5_file = None
            self._dataset = None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


def wrap_longitude(lon: float) -> float:
    """Wraps longitude to standard geographic range [-180.0, +180.0]."""
    while lon > 180.0:
        lon -= 360.0
    while lon < -180.0:
        lon += 360.0
    return lon


def compute_wrapped_delta_lon(lon_curr: float, lon_prev: float) -> float:
    """Calculates shortest signed circular longitude difference in [-180.0, +180.0]."""
    diff = lon_curr - lon_prev
    return wrap_longitude(diff)


def _parse_timestamp(ts_val: Any) -> datetime:
    """Parses meteorological timestamp string into datetime."""
    from datetime import datetime
    ts_clean = str(ts_val).strip()
    if len(ts_clean) == 10:
        return datetime.strptime(ts_clean, "%Y%m%d%H")
    elif len(ts_clean) == 12:
        return datetime.strptime(ts_clean, "%Y%m%d%H%M")
    else:
        return datetime.strptime(ts_clean[:10], "%Y%m%d%H")


class AnchoredCycloneCenterDataset(Dataset):
    """
    PyTorch Dataset for Anchored / Relative Cyclone Center Detection.
    
    Pairs multi-spectral satellite imagery (IR, WV, VIS, PMW) with the preceding
    known cyclone center observation to predict the relative displacement vector
    [delta_lat, delta_lon].
    
    Data Schema:
        - Image: (4, 128, 128) float32 in range [0.0, 1.0]
        - Prior State Vector: [prev_lat / 90.0, prev_lon / 180.0, delta_time_hours / 24.0]
        - Target Displacement Vector: [delta_lat / 10.0, wrapped_delta_lon / 10.0]
    """

    def __init__(
        self,
        h5_path: Optional[str] = None,
        npy_path: Optional[str] = None,
        indices: Optional[Union[List[int], np.ndarray]] = None,
        transform: Optional[Any] = None,
        h5_key: str = "Images",
        filter_first_obs: bool = True
    ):
        super().__init__()
        self.h5_path, self.npy_path = resolve_dataset_paths(h5_path, npy_path)
        self.h5_key = h5_key
        self.transform = transform
        self.filter_first_obs = filter_first_obs

        if not os.path.exists(self.npy_path):
            raise FileNotFoundError(f"Labels NPY file not found at: {self.npy_path}")

        self.labels = np.load(self.npy_path, allow_pickle=True)
        all_indices = np.array(indices, dtype=np.int64) if indices is not None else np.arange(len(self.labels), dtype=np.int64)

        # Build chronological sequences per storm across the provided indices
        # Label Columns: 0=basin, 1=storm_id, 2=lon, 3=lat, 4=timestamp, 5=wind, 6=flag, 7=pres
        from datetime import datetime
        storm_obs = {}
        for real_idx in all_indices:
            s_id = str(self.labels[real_idx, 1]).strip()
            ts_dt = _parse_timestamp(self.labels[real_idx, 4])
            if s_id not in storm_obs:
                storm_obs[s_id] = {}
            if ts_dt not in storm_obs[s_id]:
                storm_obs[s_id][ts_dt] = {
                    "real_idx": real_idx,
                    "lon": float(self.labels[real_idx, 2]),
                    "lat": float(self.labels[real_idx, 3]),
                    "ts_str": str(self.labels[real_idx, 4]).strip(),
                    "ts_dt": ts_dt
                }

        storm_sorted_ts = {s_id: sorted(obs.keys()) for s_id, obs in storm_obs.items()}

        self.anchored_records = []
        self.excluded_first_obs_indices = []

        for real_idx in all_indices:
            s_id = str(self.labels[real_idx, 1]).strip()
            curr_dt = _parse_timestamp(self.labels[real_idx, 4])
            curr_lat = float(self.labels[real_idx, 3])
            curr_lon = float(self.labels[real_idx, 2])

            sorted_ts = storm_sorted_ts[s_id]
            curr_pos = sorted_ts.index(curr_dt)

            if curr_pos == 0:
                self.excluded_first_obs_indices.append(real_idx)
                if not self.filter_first_obs:
                    self.anchored_records.append(None)
            else:
                prev_dt = sorted_ts[curr_pos - 1]
                prev_obs = storm_obs[s_id][prev_dt]
                time_diff_hours = (curr_dt - prev_dt).total_seconds() / 3600.0

                delta_lat = curr_lat - prev_obs["lat"]
                delta_lon = compute_wrapped_delta_lon(curr_lon, prev_obs["lon"])

                self.anchored_records.append({
                    "real_idx": real_idx,
                    "storm_id": s_id,
                    "curr_lat": curr_lat,
                    "curr_lon": curr_lon,
                    "curr_ts": str(self.labels[real_idx, 4]).strip(),
                    "prev_lat": prev_obs["lat"],
                    "prev_lon": prev_obs["lon"],
                    "prev_ts": prev_obs["ts_str"],
                    "delta_time_hours": time_diff_hours,
                    "delta_lat": delta_lat,
                    "delta_lon": delta_lon
                })

        # HDF5 file handle (lazy initialized)
        self._h5_file = None
        self._dataset = None

    def _init_h5_handle(self):
        if self._h5_file is None:
            if not os.path.exists(self.h5_path):
                raise FileNotFoundError(f"HDF5 image file not found at: {self.h5_path}")
            self._h5_file = h5py.File(self.h5_path, "r")
            if self.h5_key not in self._h5_file:
                raise KeyError(f"Key '{self.h5_key}' not found in HDF5 file.")
            self._dataset = self._h5_file[self.h5_key]

    def __len__(self) -> int:
        return len(self.anchored_records)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        self._init_h5_handle()
        rec = self.anchored_records[idx]
        real_idx = rec["real_idx"]

        # 1. Read and clean raw image
        raw_img = self._dataset[real_idx]
        clean_img = np.nan_to_num(raw_img, nan=0.0, posinf=255.0, neginf=0.0)
        tensor_img = torch.from_numpy(clean_img).permute(2, 0, 1).float()
        tensor_img = torch.clamp(tensor_img / 255.0, 0.0, 1.0)

        if self.transform is not None:
            tensor_img = self.transform(tensor_img)

        # 2. Construct Prior State: [prev_lat / 90.0, prev_lon / 180.0, dt / 24.0]
        prior_state = torch.tensor([
            rec["prev_lat"] / 90.0,
            rec["prev_lon"] / 180.0,
            rec["delta_time_hours"] / 24.0
        ], dtype=torch.float32)

        # 3. Construct Delta Target: [delta_lat / 10.0, delta_lon / 10.0]
        delta_target = torch.tensor([
            rec["delta_lat"] / 10.0,
            rec["delta_lon"] / 10.0
        ], dtype=torch.float32)

        return tensor_img, prior_state, delta_target

    def get_metadata(self, idx: int) -> Dict[str, Any]:
        rec = self.anchored_records[idx]
        return {
            "dataset_index": rec["real_idx"],
            "storm_id": rec["storm_id"],
            "current_timestamp": rec["curr_ts"],
            "previous_timestamp": rec["prev_ts"],
            "current_latitude": rec["curr_lat"],
            "current_longitude": rec["curr_lon"],
            "previous_latitude": rec["prev_lat"],
            "previous_longitude": rec["prev_lon"],
            "delta_time_hours": rec["delta_time_hours"],
            "delta_latitude": rec["delta_lat"],
            "delta_longitude": rec["delta_lon"]
        }

    def close(self):
        if self._h5_file is not None:
            self._h5_file.close()
            self._h5_file = None
            self._dataset = None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

