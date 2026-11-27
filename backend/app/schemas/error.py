from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime

class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: str
    request_id: str

class ErrorResponse(BaseModel):
    error: ErrorDetail
