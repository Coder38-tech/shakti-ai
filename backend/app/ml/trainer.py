import torch
import torch.nn as nn
from torch.utils.data import DataLoader
import os
import json
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MLTrainer:
    def __init__(self, model: nn.Module, model_name: str, save_dir: str, device="cpu", use_mixed_precision=False):
        self.model = model
        self.model_name = model_name
        self.save_dir = save_dir
        self.device = torch.device("cuda" if torch.cuda.is_available() else device)
        self.model.to(self.device)
        self.use_mixed_precision = use_mixed_precision and self.device.type == "cuda"
        
        if self.use_mixed_precision:
            self.scaler = torch.amp.GradScaler('cuda')
        else:
            self.scaler = None
            
        os.makedirs(self.save_dir, exist_ok=True)
        
    def compile(self, optimizer, criterion, scheduler=None):
        self.optimizer = optimizer
        self.criterion = criterion
        self.scheduler = scheduler
        
    def train(self, train_loader: DataLoader, val_loader: DataLoader, epochs: int, patience: int = 5):
        best_val_loss = float('inf')
        patience_counter = 0
        
        logger.info(f"Starting training for {self.model_name} on {self.device}")
        
        for epoch in range(epochs):
            # Training Phase
            self.model.train()
            train_loss = 0.0
            
            for batch_x, batch_y in train_loader:
                batch_x, batch_y = batch_x.to(self.device), batch_y.to(self.device)
                self.optimizer.zero_grad()
                
                if self.use_mixed_precision:
                    with torch.amp.autocast('cuda'):
                        outputs = self.model(batch_x)
                        loss = self.criterion(outputs, batch_y)
                    self.scaler.scale(loss).backward()
                    self.scaler.step(self.optimizer)
                    self.scaler.update()
                else:
                    outputs = self.model(batch_x)
                    loss = self.criterion(outputs, batch_y)
                    loss.backward()
                    self.optimizer.step()
                    
                train_loss += loss.item() * batch_x.size(0)
                
            train_loss /= len(train_loader.dataset)
            
            # Validation Phase
            self.model.eval()
            val_loss = 0.0
            
            with torch.no_grad():
                for batch_x, batch_y in val_loader:
                    batch_x, batch_y = batch_x.to(self.device), batch_y.to(self.device)
                    
                    if self.use_mixed_precision:
                        with torch.amp.autocast('cuda'):
                            outputs = self.model(batch_x)
                            loss = self.criterion(outputs, batch_y)
                    else:
                        outputs = self.model(batch_x)
                        loss = self.criterion(outputs, batch_y)
                        
                    val_loss += loss.item() * batch_x.size(0)
                    
            val_loss /= len(val_loader.dataset)
            
            if self.scheduler:
                self.scheduler.step(val_loss)
                
            logger.info(f"Epoch {epoch+1}/{epochs} - Train Loss: {train_loss:.4f} - Val Loss: {val_loss:.4f}")
            
            # Early Stopping & Checkpointing
            if val_loss < best_val_loss:
                best_val_loss = val_loss
                patience_counter = 0
                checkpoint_path = os.path.join(self.save_dir, "best.pt")
                torch.save(self.model.state_dict(), checkpoint_path)
                logger.info(f"Saved best model checkpoint to {checkpoint_path}")
            else:
                patience_counter += 1
                if patience_counter >= patience:
                    logger.info("Early stopping triggered.")
                    break
                    
        # Save experiment run metadata
        self._save_run_record(epochs, best_val_loss)
        
    def _save_run_record(self, epochs: int, best_val_loss: float):
        record = {
            "model_name": self.model_name,
            "timestamp": datetime.now().isoformat(),
            "epochs_run": epochs,
            "best_val_loss": best_val_loss,
            "device": str(self.device)
        }
        with open(os.path.join(self.save_dir, "run_record.json"), "w") as f:
            json.dump(record, f, indent=4)
