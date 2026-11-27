from sqlalchemy import Column, String, Float, DateTime, JSON
from sqlalchemy.sql import func
from app.core.database import Base
import uuid

class ModelRegistryModel(Base):
    __tablename__ = "model_registry"

    model_name = Column(String, primary_key=True)
    version = Column(String, nullable=False)
    task = Column(String, nullable=False) # CENTER_DETECTION, INTENSITY, RI, TRACK
    framework = Column(String, nullable=False) # PyTorch, ONNX, etc.
    dataset = Column(String, nullable=True)
    dataset_version = Column(String, nullable=True)
    checkpoint_path = Column(String, nullable=True)
    status = Column(String, nullable=False, default="NOT_TRAINED") # TRAINED, TRAINING, NOT_TRAINED, FAILED, UNAVAILABLE
    training_date = Column(DateTime(timezone=True), nullable=True)
    metrics = Column(JSON, nullable=True)
    inference_latency = Column(Float, nullable=True)
    device = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
