from fastapi import Request
from fastapi.responses import JSONResponse
from datetime import datetime, timezone
import uuid
from typing import Optional

class ShaktiAIException(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400, details: Optional[dict] = None):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        self.request_id = str(uuid.uuid4())
        self.timestamp = datetime.now(timezone.utc).isoformat()
        super().__init__(self.message)

class ModelNotTrainedException(ShaktiAIException):
    def __init__(self, model_name: str, message: str = "The requested model is not trained or available."):
        super().__init__(
            code="MODEL_NOT_TRAINED",
            message=message,
            status_code=503,
            details={
                "model_name": model_name,
                "status": "UNAVAILABLE"
            }
        )

async def shakti_ai_exception_handler(request: Request, exc: ShaktiAIException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
                "timestamp": exc.timestamp,
                "request_id": exc.request_id
            }
        }
    )
