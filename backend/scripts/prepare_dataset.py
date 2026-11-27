import os
import json
import pandas as pd
import numpy as np
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def prepare_dataset():
    raw_file = os.path.join(os.path.dirname(__file__), "..", "data", "raw", "ibtracs_ni.csv")
    processed_dir = os.path.join(os.path.dirname(__file__), "..", "data", "processed")
    os.makedirs(processed_dir, exist_ok=True)
    
    if not os.path.exists(raw_file):
        logger.error("DATASET_NOT_AVAILABLE: Raw IBTrACS file not found.")
        import sys
        sys.exit(1)

    logger.info("Loading raw dataset...")
    # Read keeping all rows first, then drop the units row (index 0)
    df = pd.read_csv(raw_file, low_memory=False)
    df = df.iloc[1:].copy()
    
    logger.info(f"Total raw observations (excluding units): {len(df)}")
    
    # 1. Clean Coordinates & Wind
    # Replace empty strings with NaN
    df.replace(r'^\s*$', np.nan, regex=True, inplace=True)
    
    # Ensure columns used in downstream scripts are numeric
    df['USA_LAT'] = pd.to_numeric(df['USA_LAT'], errors='coerce')
    df['USA_LON'] = pd.to_numeric(df['USA_LON'], errors='coerce')
    df['USA_WIND'] = pd.to_numeric(df['USA_WIND'], errors='coerce')
    if 'USA_PRES' in df.columns:
        df['USA_PRES'] = pd.to_numeric(df['USA_PRES'], errors='coerce')
    
    # Fallback to DS824 values since they are heavily populated for NI basin
    df['DS824_WIND'] = pd.to_numeric(df['DS824_WIND'], errors='coerce')
    df['USA_WIND'] = df['USA_WIND'].fillna(df['DS824_WIND'])
    df['WIND'] = df['USA_WIND']
    
    # Fill LAT/LON
    df['LAT'] = pd.to_numeric(df['LAT'], errors='coerce')
    df['LON'] = pd.to_numeric(df['LON'], errors='coerce')
    df['USA_LAT'] = df['USA_LAT'].fillna(df['LAT'])
    df['USA_LON'] = df['USA_LON'].fillna(df['LON'])
    
    # Drop rows without wind or coordinates
    df = df.dropna(subset=['WIND', 'USA_LAT', 'USA_LON'])
    
    # 2. Extract Time
    df['ISO_TIME'] = pd.to_datetime(df['ISO_TIME'])
    df['YEAR'] = df['ISO_TIME'].dt.year
    
    # Sort by Storm and Time to ensure sequence is valid for LSTMs
    df = df.sort_values(by=['SID', 'ISO_TIME'])
    
    # Only keep storms after 1990 for relevance
    df = df[df['YEAR'] >= 1990]
    
    # 3. Calculate Rapid Intensification (RI)
    # 30 knots in 24 hours (8 timesteps of 3-hour intervals)
    df['WIND_24H_FUTURE'] = df.groupby('SID')['WIND'].shift(-8)
    df['IS_RI'] = ((df['WIND_24H_FUTURE'] - df['WIND']) >= 30).astype(int)
    
    # Fill NaN for IS_RI with 0
    df['IS_RI'] = df['IS_RI'].fillna(0)
    
    # 4. Strict Temporal Split (No Data Leakage)
    train_df = df[df['YEAR'] < 2018]
    val_df = df[(df['YEAR'] >= 2018) & (df['YEAR'] < 2021)]
    test_df = df[df['YEAR'] >= 2021]
    
    logger.info(f"Train obs: {len(train_df)}, Val obs: {len(val_df)}, Test obs: {len(test_df)}")
    
    train_df.to_csv(os.path.join(processed_dir, "train.csv"), index=False)
    val_df.to_csv(os.path.join(processed_dir, "val.csv"), index=False)
    test_df.to_csv(os.path.join(processed_dir, "test.csv"), index=False)
    
    # 5. Manifest
    manifest = {
        "source": "NOAA IBTrACS v04r01 NI",
        "download_date": datetime.now().isoformat(),
        "total_storms": df['SID'].nunique(),
        "total_observations": len(df),
        "split": {
            "train_years": "<2018",
            "train_size": len(train_df),
            "val_years": "2018-2020",
            "val_size": len(val_df),
            "test_years": ">=2021",
            "test_size": len(test_df)
        }
    }
    
    manifest_dir = os.path.join(os.path.dirname(__file__), "..", "data", "manifests")
    os.makedirs(manifest_dir, exist_ok=True)
    with open(os.path.join(manifest_dir, "dataset_manifest.json"), "w") as f:
        json.dump(manifest, f, indent=4)
        
    logger.info("Dataset preparation complete.")

if __name__ == "__main__":
    prepare_dataset()
