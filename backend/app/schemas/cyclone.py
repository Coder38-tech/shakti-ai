from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime

class CycloneBase(BaseModel):
    name: Optional[str] = None
    basin: str
    current_category: str
    is_active: bool = True

class CycloneCreate(CycloneBase):
    pass

class CycloneResponse(CycloneBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # ML Inferred / Latest Observation fields mapped for Frontend
    wind_speed: Optional[float] = None
    pressure: Optional[float] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    movement_direction: Optional[float] = None
    movement_speed: Optional[float] = None
    model_confidence: Optional[float] = None
    rapid_intensification: Optional[bool] = None

    model_config = ConfigDict(from_attributes=True)

class CycloneObservationBase(BaseModel):
    cyclone_id: str
    timestamp: datetime
    latitude: float
    longitude: float
    wind_speed_kmh: float
    pressure_hpa: Optional[float] = None
    provider: str

class CycloneObservationCreate(CycloneObservationBase):
    pass

class CycloneObservationResponse(CycloneObservationBase):
    id: str
    model_config = ConfigDict(from_attributes=True)
