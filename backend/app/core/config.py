import os
from typing import List, Union
from pydantic_settings import BaseSettings, SettingsConfigDict

_base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
_backend_env = os.path.join(_base_dir, ".env")
_root_env = os.path.join(os.path.dirname(_base_dir), ".env")

class Settings(BaseSettings):
    PROJECT_NAME: str = "SHAKTI AI API"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = False
    
    # CORS
    BACKEND_CORS_ORIGINS: Union[str, List[str]] = []
    
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./shakti_ai.db"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Qdrant
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str = ""
    
    # OpenAI (legacy)
    OPENAI_API_KEY: str = ""
    
    # Google Gemini
    GEMINI_API_KEY: str = ""
    
    # MOSDAC Satellite Ingestion
    MOSDAC_USERNAME: str = ""
    MOSDAC_PASSWORD: str = ""
    MOSDAC_BASE_URL: str = "https://mosdac.gov.in"
    MOSDAC_INGESTION_ENABLED: bool = False
    MOSDAC_POLL_INTERVAL_SECONDS: int = 1800
    MOSDAC_DATASET_ID: str = "3SIMG_L1B_STD"
    MOSDAC_MAX_RETRIES: int = 3
    MOSDAC_RETRY_DELAY_SECONDS: int = 30
    
    model_config = SettingsConfigDict(
        env_file=(_root_env, _backend_env), 
        env_file_encoding="utf-8", 
        case_sensitive=True,
        extra="ignore"
    )

    def get_cors_origins(self) -> List[str]:
        if isinstance(self.BACKEND_CORS_ORIGINS, str):
            return [x.strip() for x in self.BACKEND_CORS_ORIGINS.split(",") if x.strip()]
        return self.BACKEND_CORS_ORIGINS

settings = Settings()
