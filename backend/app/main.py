from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.logging import logger
from app.core.exceptions import ShaktiAIException, shakti_ai_exception_handler
from app.api.routes import health, cyclones, ml, models
from app.cache.redis import cache
from app.services.ingestion_service import ingestion_service
from contextlib import asynccontextmanager

# Import all models to ensure SQLAlchemy registers them before creating mappers
import app.models.registry
import app.models.cyclone
import app.models.prediction

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info(f"Starting {settings.PROJECT_NAME} Phase 2 Backend...")
    await cache.connect()
    await ingestion_service.start()
    yield
    # Shutdown
    logger.info("Shutting down...")
    await ingestion_service.stop()
    await cache.disconnect()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="SHAKTI AI API - AI/ML Based System for Tropical Cyclone Prediction",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS
cors_origins = settings.get_cors_origins()
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Exception Handlers
app.add_exception_handler(ShaktiAIException, shakti_ai_exception_handler)

# Routers
app.include_router(health.router, prefix=f"{settings.API_V1_STR}/health", tags=["Health"])
app.include_router(cyclones.router, prefix=f"{settings.API_V1_STR}/cyclones", tags=["Cyclones"])
app.include_router(ml.router, prefix=f"{settings.API_V1_STR}/ml", tags=["Machine Learning"])
app.include_router(models.router, prefix=f"{settings.API_V1_STR}/models", tags=["Models"])

# AI/ML phase 5
from app.api.routes import ai
app.include_router(ai.router, prefix=f"{settings.API_V1_STR}/ai", tags=["AI Intelligence"])

# Phase 6 Replay
from app.api.routes import replay
app.include_router(replay.router, prefix=f"{settings.API_V1_STR}/replay", tags=["Replay"])

@app.get("/")
async def root():
    return {"message": f"Welcome to {settings.PROJECT_NAME}", "docs": "/docs"}
