from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.schemas.ml import (
    ModelStatus,
    CenterPredictionResponse,
    IntensityPredictionResponse,
    RIPredictionResponse,
    TrackPredictionResponse,
    TrackForecastPoint
)

class UnifiedForecastRequest(BaseModel):
    """
    Request schema for the unified cyclone intelligence pipeline.
    Minimally requires cyclone_id; automatically retrieves historical observations
    from the verified database.
    """
    cyclone_id: str
    current_timestamp: Optional[datetime] = None
    # Optional ad-hoc override features if querying without a database record
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    wind_knots: Optional[float] = None
    pressure_hpa: Optional[float] = None
    # Optional raw satellite product source (e.g. "REAL_MOSDAC_FILE", "REAL_MOSDAC_INSAT3DS", "SYNTHETIC_TEST_FIXTURE")
    satellite_source: Optional[str] = None
    satellite_file_path: Optional[str] = None
    crop_size_km: Optional[float] = Field(default=500.0, description="Spatial cropping window in kilometers")
    # Optional preprocessed satellite imagery tensor (B, 4, 128, 128)
    image: Optional[List[List[List[float]]]] = None

class UnifiedForecastMetadata(BaseModel):
    evaluation_timestamp: str
    models_invoked: List[str]
    total_latency_ms: int
    observation_count: int
    active_cyclone: bool
    satellite_source: Optional[str] = None
    persistence_status: Optional[str] = None

class UnifiedForecastResponse(BaseModel):
    """
    Comprehensive, unified multi-modal forecast response combining
    Center Detection, Intensity Estimation, Rapid Intensification, and Track Forecasting
    with granular scientific provenance.
    """
    cyclone_id: str
    timestamp: str
    center: CenterPredictionResponse
    intensity: Optional[IntensityPredictionResponse] = None
    rapid_intensification: Optional[RIPredictionResponse] = None
    track_forecast: Optional[TrackPredictionResponse] = None
    satellite_observation: Optional[Dict[str, Any]] = None
    metadata: UnifiedForecastMetadata
    provenance: Dict[str, str] = Field(
        default_factory=dict,
        description="Explicit source provenance per model component: DATABASE_OBSERVED, REAL_MOSDAC_INSAT3DS, MODEL_PREDICTED_ANCHORED, FALLBACK_NO_ANCHOR, MODEL_PREDICTED, DERIVED, INSUFFICIENT_OBSERVATIONS"
    )
    warnings: List[str] = Field(default_factory=list)