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

class TrackSequenceDataset(Dataset):
    def __init__(self, csv_file, seq_len=8, pred_len=16):
        df = pd.read_csv(csv_file)
        # Sort by storm and time
        df['ISO_TIME'] = pd.to_datetime(df['ISO_TIME'])
        df = df.sort_values(by=['SID', 'ISO_TIME'])
        
        # Features: Lat, Lon, Wind, Pres
        for col in ['USA_LAT', 'USA_LON', 'USA_WIND', 'USA_PRES']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # Normalize
        df['USA_LAT_N'] = df['USA_LAT'] / 30.0
        df['USA_LON_N'] = (df['USA_LON'] - 40.0) / 60.0
        df['USA_WIND_N'] = df['USA_WIND'].fillna(0) / 150.0
        df['USA_PRES_N'] = (df['USA_PRES'].fillna(1000) - 900) / 150.0
        
        self.X = []
        self.y = []
        
        # Build sequences per storm
        for sid, group in df.groupby('SID'):
            group_vals = group[['USA_LAT_N', 'USA_LON_N', 'USA_WIND_N', 'USA_PRES_N']].values
            
            # Require at least seq_len + pred_len observations
            if len(group_vals) < seq_len + pred_len:
                continue
                
            for i in range(len(group_vals) - seq_len - pred_len + 1):
                # Input sequence
                seq_x = group_vals[i : i+seq_len]
                # Target sequence (Lat, Lon for future timesteps)
                seq_y = group_vals[i+seq_len : i+seq_len+pred_len, :2] # Only Lat/Lon
                
                self.X.append(seq_x)
                self.y.append(seq_y.flatten()) # Flatten to 1D for easy FC output mapping
                
        self.X = torch.tensor(np.array(self.X), dtype=torch.float32)
        self.y = torch.tensor(np.array(self.y), dtype=torch.float32)
        
    def __len__(self):
        return len(self.X)
        
    def __getitem__(self, idx):
        return self.X[idx], self.y[idx]

class TrackModel(nn.Module):
    def __init__(self, input_size=4, hidden_size=128, num_layers=2, pred_len=16):
        super().__init__()
        self.lstm = nn.LSTM(input_size, hidden_size, num_layers, batch_first=True)
        self.fc = nn.Linear(hidden_size, pred_len * 2) # Lat, Lon per step
        
    def forward(self, x):
        out, _ = self.lstm(x)
        out = out[:, -1, :] # Last sequence hidden state
        out = self.fc(out)
        return out

def train_track():
    processed_dir = os.path.join(os.path.dirname(__file__), "..", "data", "processed")
    if not os.path.exists(os.path.join(processed_dir, "train.csv")):
        logger.error("MODEL_NOT_TRAINED: Processed dataset unavailable.")
        return
        
    train_dataset = TrackSequenceDataset(os.path.join(processed_dir, "train.csv"))
    val_dataset = TrackSequenceDataset(os.path.join(processed_dir, "val.csv"))
    
    if len(train_dataset) == 0:
        logger.error("DATASET_NOT_AVAILABLE: Not enough sequence data for Track model.")
        return
        
    train_loader = DataLoader(train_dataset, batch_size=32, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=32, shuffle=False)
    
    model = TrackModel()
    
    save_dir = os.path.join(os.path.dirname(__file__), "..", "models", "track_predictor")
    trainer = MLTrainer(model, "TrackForecasting-v1", save_dir)
    
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    criterion = nn.MSELoss()
    
    trainer.compile(optimizer, criterion)
    trainer.train(train_loader, val_loader, epochs=50, patience=10)
    
    # TrackPredictor load() expects _lstm and _fc suffixes for state_dicts.
    # MLTrainer saves the full model state_dict to best.pt.
    # To conform to Phase 5's ML interface for TrackPredictor:
    checkpoint_path = os.path.join(save_dir, "best.pt")
    full_state = torch.load(checkpoint_path)
    lstm_state = {k.replace('lstm.', ''): v for k, v in full_state.items() if 'lstm.' in k}
    fc_state = {k.replace('fc.', ''): v for k, v in full_state.items() if 'fc.' in k}
    torch.save(lstm_state, checkpoint_path + "_lstm")
    torch.save(fc_state, checkpoint_path + "_fc")
    logger.info("Saved isolated LSTM and FC states for inference layer compatibility.")

if __name__ == "__main__":
    train_track()
