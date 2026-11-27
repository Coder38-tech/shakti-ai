import os
import torch
import torch.nn as nn
import pandas as pd
import numpy as np
from torch.utils.data import Dataset, DataLoader
from app.ml.trainer import MLTrainer
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class IntensityDataset(Dataset):
    def __init__(self, csv_file):
        df = pd.read_csv(csv_file)
        
        # We need historical features. We'll use Lat, Lon, Month, and Year as proxy features
        # for a simple baseline in this architecture.
        df['MONTH'] = pd.to_datetime(df['ISO_TIME']).dt.month
        
        for col in ['USA_LAT', 'USA_LON', 'YEAR', 'USA_WIND']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        features = df[['USA_LAT', 'USA_LON', 'YEAR', 'MONTH']].fillna(0).values
        targets = df['USA_WIND'].fillna(0).values
        
        # Normalize features (simple min-max scaling for demo purposes)
        self.X = torch.tensor(features, dtype=torch.float32)
        # Assuming typical ranges: Lat(0-30), Lon(40-100), Year(1990-2023), Month(1-12)
        self.X[:, 0] = self.X[:, 0] / 30.0
        self.X[:, 1] = (self.X[:, 1] - 40.0) / 60.0
        self.X[:, 2] = (self.X[:, 2] - 1990.0) / 33.0
        self.X[:, 3] = self.X[:, 3] / 12.0
        
        self.y = torch.tensor(targets, dtype=torch.float32).unsqueeze(1)
        
    def __len__(self):
        return len(self.X)
        
    def __getitem__(self, idx):
        return self.X[idx], self.y[idx]

def train_intensity():
    processed_dir = os.path.join(os.path.dirname(__file__), "..", "data", "processed")
    if not os.path.exists(os.path.join(processed_dir, "train.csv")):
        logger.error("MODEL_NOT_TRAINED: Processed dataset unavailable.")
        return
        
    train_dataset = IntensityDataset(os.path.join(processed_dir, "train.csv"))
    val_dataset = IntensityDataset(os.path.join(processed_dir, "val.csv"))
    
    train_loader = DataLoader(train_dataset, batch_size=32, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=32, shuffle=False)
    
    # Simple MLP
    model = nn.Sequential(
        nn.Linear(4, 64),
        nn.ReLU(),
        nn.Linear(64, 32),
        nn.ReLU(),
        nn.Linear(32, 1)
    )
    
    save_dir = os.path.join(os.path.dirname(__file__), "..", "models", "intensity")
    trainer = MLTrainer(model, "IntensityEstimation-v1", save_dir)
    
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    criterion = nn.MSELoss()
    
    trainer.compile(optimizer, criterion)
    trainer.train(train_loader, val_loader, epochs=50, patience=10)

if __name__ == "__main__":
    train_intensity()
