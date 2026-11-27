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

class RIDataset(Dataset):
    def __init__(self, csv_file):
        df = pd.read_csv(csv_file)
        df['MONTH'] = pd.to_datetime(df['ISO_TIME']).dt.month
        
        # Features: Lat, Lon, Current Wind, Month
        for col in ['USA_LAT', 'USA_LON', 'USA_WIND', 'IS_RI']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        features = df[['USA_LAT', 'USA_LON', 'USA_WIND', 'MONTH']].fillna(0).values
        targets = df['IS_RI'].fillna(0).values
        
        self.X = torch.tensor(features, dtype=torch.float32)
        # Normalize
        self.X[:, 0] = self.X[:, 0] / 30.0
        self.X[:, 1] = (self.X[:, 1] - 40.0) / 60.0
        self.X[:, 2] = self.X[:, 2] / 150.0 # Normalize wind up to 150 kts
        self.X[:, 3] = self.X[:, 3] / 12.0
        
        self.y = torch.tensor(targets, dtype=torch.float32).unsqueeze(1)
        
    def __len__(self):
        return len(self.X)
        
    def __getitem__(self, idx):
        return self.X[idx], self.y[idx]

def train_ri():
    processed_dir = os.path.join(os.path.dirname(__file__), "..", "data", "processed")
    if not os.path.exists(os.path.join(processed_dir, "train.csv")):
        logger.error("MODEL_NOT_TRAINED: Processed dataset unavailable.")
        return
        
    train_dataset = RIDataset(os.path.join(processed_dir, "train.csv"))
    val_dataset = RIDataset(os.path.join(processed_dir, "val.csv"))
    
    # Note: For RI (Rapid Intensification), class imbalance is severe.
    # We should calculate pos_weight for BCEWithLogitsLoss.
    num_pos = train_dataset.y.sum()
    num_neg = len(train_dataset) - num_pos
    pos_weight = torch.tensor([num_neg / num_pos if num_pos > 0 else 1.0], dtype=torch.float32)
    
    train_loader = DataLoader(train_dataset, batch_size=32, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=32, shuffle=False)
    
    model = nn.Sequential(
        nn.Linear(4, 64),
        nn.ReLU(),
        nn.Dropout(0.3),
        nn.Linear(64, 1) # Outputting logits
    )
    
    save_dir = os.path.join(os.path.dirname(__file__), "..", "models", "rapid_intensification")
    trainer = MLTrainer(model, "RIPrediction-v1", save_dir)
    
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    # Using BCEWithLogitsLoss for numerical stability with pos_weight
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight.to(trainer.device))
    
    trainer.compile(optimizer, criterion)
    trainer.train(train_loader, val_loader, epochs=50, patience=10)

if __name__ == "__main__":
    train_ri()
