from pydantic import BaseModel
from typing import Dict

class ComponentHealth(BaseModel):
    status: str  # "operational", "degraded", "down"
    details: Dict[str, str] = {}

class HealthResponse(BaseModel):
    status: str
    version: str
    components: Dict[str, ComponentHealth]
