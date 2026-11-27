from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class ModelStatus(BaseModel):
    name: str
    version: str
    status: str  # "TRAINED", "UNAVAILABLE", "TRAINING"

class Coordinate(BaseModel):
    latitude: float
    longitude: float

# Request Schemas for ML Inference
class IntensityPredictionRequest(BaseModel):
    cyclone_id: str
    latitude: float
    longitude: float
    year: int
    month: int

class RIPredictionRequest(BaseModel):
    cyclone_id: str
    latitude: float
    longitude: float
    wind_knots: float
    month: int

class TrackObservationInput(BaseModel):
    latitude: float
    longitude: float
    wind_knots: float
    pressure_hpa: float

class TrackPredictionRequest(BaseModel):
    cyclone_id: str
    observations: List[TrackObservationInput]

class TrackForecastPoint(BaseModel):
    lead_hours: int
    latitude: float
    longitude: float
    confidence: float

class TrackPredictionResponse(BaseModel):
    cyclone_id: str
    model: ModelStatus
    forecast: List[TrackForecastPoint]
    generated_at: str
    latency_ms: int

class IntensityPredictionResponse(BaseModel):
    cyclone_id: str
    model: ModelStatus
    maximum_sustained_wind_kmh: float
    central_pressure_hpa: Optional[float] = None
    classification: str
    confidence: float
    generated_at: str
    latency_ms: int

class RIPredictionResponse(BaseModel):
    cyclone_id: str
    model: ModelStatus
    risk_probability: float
    classification: str
    confidence: float
    generated_at: str
    latency_ms: int

# Center Detection Schemas (Phase 4.6B Anchored Model Integration)
class CenterPredictionRequest(BaseModel):
    cyclone_id: Optional[str] = None
    current_timestamp: Optional[datetime] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    delta_time_hours: Optional[float] = None
    # Optional image representation (if omitted, standard normalized zero/overpass tensor is used)
    image: Optional[List[List[List[float]]]] = None

class CenterPredictionResponse(BaseModel):
    cyclone_id: Optional[str] = None
    model: ModelStatus
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    delta_latitude: Optional[float] = None
    delta_longitude: Optional[float] = None
    previous_latitude: Optional[float] = None
    previous_longitude: Optional[float] = None
    delta_time_hours: Optional[float] = None
    source: str  # "MODEL_PREDICTED_ANCHORED", "FALLBACK_NO_ANCHOR", "DATABASE_OBSERVED"
    status: str  # "PREDICTED", "INITIAL_OBSERVATION_NO_ANCHOR"
    confidence: float = 0.0
    generated_at: str
    latency_ms: int
    warnings: Optional[List[str]] = None

