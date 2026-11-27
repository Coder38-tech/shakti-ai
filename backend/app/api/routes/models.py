from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Dict, Any

from app.core.database import get_db
from app.models.registry import ModelRegistryModel
from app.ml.service import ml_service

router = APIRouter()

@router.get("/", response_model=List[Dict[str, Any]])
async def get_models(db: AsyncSession = Depends(get_db)):
    """Return actual model registry information combined with real runtime loaded state."""
    db_models = {}
    try:
        result = await db.execute(select(ModelRegistryModel))
        records = result.scalars().all()
        for r in records:
            db_models[r.model_name] = {
                "name": r.model_name,
                "version": r.version,
                "task": r.task,
                "framework": r.framework,
                "dataset": r.dataset,
                "checkpoint_path": r.checkpoint_path,
                "db_status": r.status,
            }
    except Exception:
        pass

    # Runtime model mapping
    runtime_models = [
        ("CenterDetection-v1", ml_service.center_detector, "CENTER_DETECTION"),
        ("IntensityEstimation-v1", ml_service.intensity_estimator, "INTENSITY"),
        ("RIPrediction-v1", ml_service.ri_predictor, "RI"),
        ("TrackForecasting-v1", ml_service.track_predictor, "TRACK")
    ]

    response = []
    for model_name, model_instance, default_task in runtime_models:
        db_info = db_models.get(model_name, {})
        response.append({
            "name": model_name,
            "version": db_info.get("version", "1.0.0"),
            "task": db_info.get("task", default_task),
            "framework": db_info.get("framework", "PyTorch"),
            "status": "ACTIVE" if model_instance.is_loaded else "NOT_TRAINED",
            "is_loaded": model_instance.is_loaded,
            "device": str(model_instance.device),
            "checkpoint_path": db_info.get("checkpoint_path", f"models/{default_task.lower()}/best.pt")
        })

    return response

@router.get("/status")
async def models_status():
    return {
        "status": "operational",
        "service": "SHAKTI AI Model Registry",
        "models": {
            "center_detector": "LOADED" if ml_service.center_detector.is_loaded else "FAILED",
            "intensity_estimator": "LOADED" if ml_service.intensity_estimator.is_loaded else "FAILED",
            "ri_predictor": "LOADED" if ml_service.ri_predictor.is_loaded else "FAILED",
            "track_predictor": "LOADED" if ml_service.track_predictor.is_loaded else "FAILED"
        }
    }

@router.get("/metrics")
async def get_model_metrics():
    """Returns verified historical evaluation and benchmark metrics across all SHAKTI AI models."""
    import os
    import json
    
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    metrics_file = os.path.join(base_dir, "models", "metrics.json")
    
    if os.path.exists(metrics_file):
        try:
            with open(metrics_file, "r") as f:
                return json.load(f)
        except Exception as e:
            return {"error": f"Failed to read evaluation metrics: {str(e)}"}
            
    # Fallback to direct anchored evaluation metrics if unified file not found
    anchored_file = os.path.join(base_dir, "models", "center_detector", "anchored_evaluation_metrics.json")
    if os.path.exists(anchored_file):
        try:
            with open(anchored_file, "r") as f:
                anchored_data = json.load(f)
            return {
                "center_detector": {
                    "label": "Anchored Center Detection — Feasibility Evaluation",
                    "metrics": anchored_data.get("metrics", {})
                },
                "intensity": "EVALUATION_NOT_AVAILABLE",
                "rapid_intensification": "EVALUATION_NOT_AVAILABLE",
                "track_predictor": "EVALUATION_NOT_AVAILABLE"
            }
        except Exception:
            pass

    return {
        "center_detector": "EVALUATION_NOT_AVAILABLE",
        "intensity": "EVALUATION_NOT_AVAILABLE",
        "rapid_intensification": "EVALUATION_NOT_AVAILABLE",
        "track_predictor": "EVALUATION_NOT_AVAILABLE"
    }

