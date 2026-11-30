from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


class ModelStatus(BaseModel):
    name: str
    version: str
    status: str  # "ACTIVE", "TRAINED", "UNAVAILABLE", "TRAINING"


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
    pressure_hpa: Optional[float] = None
    timestamp: Optional[datetime] = None
    wind_unit: Optional[str] = None  # optional explicit override: "knots" | "km/h"


class TrackPredictionRequest(BaseModel):
    cyclone_id: str
    observations: List[TrackObservationInput]
    reference_timestamp: Optional[datetime] = None


class TrackForecastPoint(BaseModel):
    lead_hours: int
    forecast_timestamp: str
    latitude: float
    longitude: float
    confidence: Optional[float] = None
    confidence_status: str = "UNCALIBRATED"


class TrackPredictionResponse(BaseModel):
    cyclone_id: str
    model: ModelStatus
    status: str = "PREDICTED"
    data_available: bool = True
    horizons_hours: List[int] = Field(default_factory=lambda: [6, 12, 24, 48])
    base_timestamp: Optional[str] = None
    forecast: List[TrackForecastPoint]
    provenance: str = "MODEL_PREDICTED"
    reason: Optional[str] = None
    warnings: Optional[List[str]] = None
    persistence_status: Optional[str] = None
    generated_at: str
    latency_ms: int


class IntensityPredictionResponse(BaseModel):
    cyclone_id: str
    model: ModelStatus
    status: str = "PREDICTED"
    data_available: bool = True
    maximum_sustained_wind_kmh: Optional[float] = None
    maximum_sustained_wind_knots: Optional[float] = None
    wind_unit: str = "km/h"
    central_pressure_hpa: Optional[float] = None
    classification: Optional[str] = None
    confidence: Optional[float] = None
    confidence_status: str = "UNCALIBRATED"
    provenance: str = "MODEL_PREDICTED"
    reason: Optional[str] = None
    persistence_status: Optional[str] = None
    generated_at: str
    latency_ms: int


class RIPredictionResponse(BaseModel):
    cyclone_id: str
    model: ModelStatus
    status: str = "PREDICTED"
    data_available: bool = True
    risk_probability: Optional[float] = None
    raw_probability: Optional[float] = None
    calibrated_probability: Optional[float] = None
    decision_threshold: Optional[float] = None
    is_ri_expected: Optional[bool] = None
    classification: Optional[str] = None
    lead_time_hours: int = 24
    confidence: Optional[float] = None
    confidence_status: str = "PLATT_SCALED_VAL_SET"
    calibration_note: Optional[str] = None
    provenance: str = "MODEL_PREDICTED"
    reason: Optional[str] = None
    persistence_status: Optional[str] = None
    generated_at: str
    latency_ms: int


# Center Detection Schemas (Phase 4.6B Anchored Model Integration)
class CenterPredictionRequest(BaseModel):
    cyclone_id: Optional[str] = None
    current_timestamp: Optional[datetime] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    delta_time_hours: Optional[float] = None
    # Optional image representation (1, 4, 128, 128) or (4, 128, 128) in [0.0, 1.0]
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
    source: str  # "MODEL_PREDICTED_ANCHORED", "FALLBACK_NO_ANCHOR", "IMAGE_NOT_PROVIDED", "SATELLITE_PARSE_ERROR"
    status: str  # "PREDICTED", "INITIAL_OBSERVATION_NO_ANCHOR", "SATELLITE_UNAVAILABLE", "INVALID_SATELLITE_INPUT"
    data_available: bool = True
    provenance: Optional[str] = None
    confidence: Optional[float] = None
    confidence_status: str = "UNCALIBRATED"
    reason: Optional[str] = None
    generated_at: str
    latency_ms: int
    warnings: Optional[List[str]] = None

