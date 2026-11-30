import math
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import torch

from app.core.database import get_db
from app.core.logging import logger
from app.repositories.cyclone import cyclone as cyclone_repo
from app.models.prediction import PredictionModel, TrackPredictionModel, IntensityPredictionModel, RIPredictionModel
from app.models.registry import ModelRegistryModel
from app.ml.service import ml_service
from app.schemas.ml import (
    ModelStatus,
    IntensityPredictionRequest,
    IntensityPredictionResponse,
    RIPredictionRequest,
    RIPredictionResponse,
    TrackPredictionRequest,
    TrackPredictionResponse,
    TrackForecastPoint,
    CenterPredictionRequest,
    CenterPredictionResponse
)
from app.schemas.orchestrator import UnifiedForecastRequest, UnifiedForecastResponse
from app.services.orchestrator_service import orchestrator_service

router = APIRouter()



@router.get("/status")
async def ml_status():
    """Returns dynamic operational status of all PyTorch ML models."""
    return {
        "status": "operational",
        "service": "SHAKTI AI Machine Learning Engine",
        "models": {
            "center_detector": {
                "loaded": ml_service.center_detector.is_loaded,
                "task": "CENTER_DETECTION",
                "device": str(ml_service.center_detector.device),
                "error": getattr(ml_service.center_detector, "load_error", None)
            },
            "intensity_estimator": {
                "loaded": ml_service.intensity_estimator.is_loaded,
                "task": "INTENSITY",
                "device": str(ml_service.intensity_estimator.device),
                "error": getattr(ml_service.intensity_estimator, "load_error", None)
            },
            "ri_predictor": {
                "loaded": ml_service.ri_predictor.is_loaded,
                "task": "RAPID_INTENSIFICATION",
                "device": str(ml_service.ri_predictor.device),
                "error": getattr(ml_service.ri_predictor, "load_error", None)
            },
            "track_predictor": {
                "loaded": ml_service.track_predictor.is_loaded,
                "task": "TRACK_FORECASTING",
                "device": str(ml_service.track_predictor.device),
                "error": getattr(ml_service.track_predictor, "load_error", None)
            }
        }
    }

@router.get("/metrics")
async def get_ml_metrics():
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
            
    return {
        "center_detector": "EVALUATION_NOT_AVAILABLE",
        "intensity": "EVALUATION_NOT_AVAILABLE",
        "rapid_intensification": "EVALUATION_NOT_AVAILABLE",
        "track_predictor": "EVALUATION_NOT_AVAILABLE"
    }


def _ensure_utc_dt(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _validate_lat_lon(lat: float, lon: float) -> None:
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise HTTPException(status_code=422, detail="Latitude and longitude must be finite numbers.")
    if not (-90.0 <= lat <= 90.0):
        raise HTTPException(status_code=422, detail="Latitude must be between -90 and 90 degrees.")
    if not (-180.0 <= lon <= 180.0):
        raise HTTPException(status_code=422, detail="Longitude must be between -180 and 180 degrees.")


async def _persist_prediction_record(
    db: AsyncSession,
    cyclone_id: str,
    model_name: str,
    pred_type: str,
    pred_ts: datetime,
    build_children,
) -> str:
    """Persist a prediction and child rows safely with rollback and deduplication."""
    try:
        cyclone_record = await cyclone_repo.get(db, cyclone_id)
        if not cyclone_record:
            return "SKIPPED_CYCLONE_NOT_IN_DB"

        reg_names = set((await db.execute(select(ModelRegistryModel.model_name))).scalars().all())
        if reg_names and model_name not in reg_names:
            logger.warning("Model '%s' not found in model_registry; skipping persistence.", model_name)
            return "SKIPPED_MODEL_UNREGISTERED"

        dup = (
            await db.execute(
                select(PredictionModel).filter(
                    PredictionModel.cyclone_id == cyclone_id,
                    PredictionModel.model_name == model_name,
                    PredictionModel.prediction_type == pred_type,
                    PredictionModel.prediction_timestamp == pred_ts,
                )
            )
        ).scalars().first()
        if dup is not None:
            return "ALREADY_PERSISTED"

        pred = PredictionModel(
            cyclone_id=cyclone_id,
            model_name=model_name,
            model_version="1.0.0",
            prediction_type=pred_type,
            prediction_timestamp=pred_ts,
        )
        db.add(pred)
        await db.flush()
        for child in build_children(pred.id):
            db.add(child)
        await db.commit()
        return "PERSISTED"
    except Exception as e:
        await db.rollback()
        logger.exception("Failed to persist %s prediction for cyclone '%s': %s", pred_type, cyclone_id, e)
        return "FAILED"


@router.post("/predict/intensity", response_model=IntensityPredictionResponse)
async def predict_intensity(
    req: IntensityPredictionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Estimates cyclone maximum sustained wind speed and IMD storm category.
    Model output is in knots; converted to km/h before IMD category mapping.
    """
    if not ml_service.intensity_estimator.is_loaded:
        raise HTTPException(
            status_code=503,
            detail="Intensity Estimation model is not loaded."
        )

    _validate_lat_lon(req.latitude, req.longitude)
    if not (1900 <= req.year <= 2100):
        raise HTTPException(status_code=422, detail="Year must be between 1900 and 2100.")
    if not (1 <= req.month <= 12):
        raise HTTPException(status_code=422, detail="Month must be between 1 and 12.")

    start_time = time.perf_counter()

    # Exact training normalization
    lat_n = req.latitude / 30.0
    lon_n = (req.longitude - 40.0) / 60.0
    year_n = (req.year - 1990.0) / 33.0
    month_n = req.month / 12.0

    input_tensor = torch.tensor([[lat_n, lon_n, year_n, month_n]], dtype=torch.float32)

    try:
        result = ml_service.get_intensity_estimation(input_tensor)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("Inference error in IntensityEstimator: %s", e)
        raise HTTPException(status_code=500, detail=f"Inference error in IntensityEstimator: {str(e)}")

    wind_knots = float(result["maximum_wind_knots"])
    max_wind_kmh = float(result["maximum_wind_kmh"])
    category = result["category"]
    latency_ms = int((time.perf_counter() - start_time) * 1000)
    pred_dt = datetime.now(timezone.utc)
    generated_at = pred_dt.isoformat()

    persistence_status = await _persist_prediction_record(
        db=db,
        cyclone_id=req.cyclone_id,
        model_name="IntensityEstimation-v1",
        pred_type="INTENSITY",
        pred_ts=pred_dt,
        build_children=lambda pid: [
            IntensityPredictionModel(
                prediction_id=pid,
                maximum_sustained_wind_kmh=max_wind_kmh,
                central_pressure_hpa=None,
                classification=category,
                confidence=None,
            )
        ],
    )

    return IntensityPredictionResponse(
        cyclone_id=req.cyclone_id,
        model=ModelStatus(
            name="IntensityEstimation-v1",
            version="1.0.0",
            status="ACTIVE"
        ),
        status="PREDICTED",
        data_available=True,
        maximum_sustained_wind_kmh=max_wind_kmh,
        maximum_sustained_wind_knots=wind_knots,
        wind_unit="km/h",
        central_pressure_hpa=None,
        classification=category,
        confidence=None,
        confidence_status="UNCALIBRATED",
        provenance="MODEL_PREDICTED",
        persistence_status=persistence_status,
        generated_at=generated_at,
        latency_ms=latency_ms
    )

@router.post("/predict/ri", response_model=RIPredictionResponse)
async def predict_rapid_intensification(
    req: RIPredictionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Predicts 24h Rapid Intensification probability (>=30 knots wind increase in 24h).
    Returns both raw sigmoid probability and validation-set Platt-calibrated probability.
    """
    if not ml_service.ri_predictor.is_loaded:
        raise HTTPException(
            status_code=503,
            detail="Rapid Intensification model is not loaded."
        )

    _validate_lat_lon(req.latitude, req.longitude)
    if not math.isfinite(req.wind_knots) or req.wind_knots < 0.0:
        raise HTTPException(status_code=422, detail="wind_knots must be a finite non-negative number.")
    if not (1 <= req.month <= 12):
        raise HTTPException(status_code=422, detail="Month must be between 1 and 12.")

    start_time = time.perf_counter()

    # Exact training normalization
    lat_n = req.latitude / 30.0
    lon_n = (req.longitude - 40.0) / 60.0
    wind_n = req.wind_knots / 150.0
    month_n = req.month / 12.0

    input_tensor = torch.tensor([[lat_n, lon_n, wind_n, month_n]], dtype=torch.float32)

    try:
        result = ml_service.get_rapid_intensification(input_tensor)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("Inference error in RIPredictor: %s", e)
        raise HTTPException(status_code=500, detail=f"Inference error in RIPredictor: {str(e)}")

    cal_prob = float(result["calibrated_probability"])
    raw_prob = float(result["raw_probability"])
    thresh = float(result["decision_threshold"])
    is_ri = bool(result["is_ri_expected"])
    classification = "Rapid Intensification Expected" if is_ri else "No Rapid Intensification"
    latency_ms = int((time.perf_counter() - start_time) * 1000)
    pred_dt = datetime.now(timezone.utc)
    generated_at = pred_dt.isoformat()

    persistence_status = await _persist_prediction_record(
        db=db,
        cyclone_id=req.cyclone_id,
        model_name="RIPrediction-v1",
        pred_type="RI",
        pred_ts=pred_dt,
        build_children=lambda pid: [
            RIPredictionModel(
                prediction_id=pid,
                risk_probability=cal_prob,
                classification=classification,
                confidence=None,
            )
        ],
    )

    return RIPredictionResponse(
        cyclone_id=req.cyclone_id,
        model=ModelStatus(
            name="RIPrediction-v1",
            version="1.0.0",
            status="ACTIVE"
        ),
        status="PREDICTED",
        data_available=True,
        risk_probability=cal_prob,
        raw_probability=raw_prob,
        calibrated_probability=cal_prob,
        decision_threshold=thresh,
        is_ri_expected=is_ri,
        classification=classification,
        lead_time_hours=24,
        confidence=None,
        confidence_status=result["calibration_status"],
        calibration_note=result["calibration_note"],
        provenance="MODEL_PREDICTED",
        persistence_status=persistence_status,
        generated_at=generated_at,
        latency_ms=latency_ms
    )

@router.post("/predict/track", response_model=TrackPredictionResponse)
async def predict_track(
    req: TrackPredictionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Forecasts cyclone track at +6h, +12h, +24h, +48h (extracted from the 16-step 3-hourly LSTM)
    from 8 sequential historical 3-hourly observations.
    """
    if not ml_service.track_predictor.is_loaded:
        raise HTTPException(
            status_code=503,
            detail="Track Prediction model is not loaded."
        )

    if len(req.observations) != 8:
        raise HTTPException(
            status_code=422,
            detail=f"Track prediction requires exactly 8 historical 3-hourly observations. Received {len(req.observations)}."
        )

    start_time = time.perf_counter()
    warnings: List[str] = []

    # Validate temporal spacing when timestamps are provided on observations
    obs_timestamps = [_ensure_utc_dt(obs.timestamp) for obs in req.observations]
    if all(ts is not None for ts in obs_timestamps):
        gaps = [
            (obs_timestamps[i] - obs_timestamps[i - 1]).total_seconds() / 3600.0
            for i in range(1, len(obs_timestamps))
        ]
        if any(g <= 0.0 or abs(g - 3.0) > 1.0 for g in gaps):
            raise HTTPException(
                status_code=422,
                detail="Observation timestamps must follow an increasing 3-hourly cadence (2.0h-4.0h intervals)."
            )
    elif any(ts is not None for ts in obs_timestamps):
        raise HTTPException(
            status_code=422,
            detail="Either provide timestamps on all 8 observations or omit them."
        )

    # Exact training normalization across all 8 sequence steps
    seq_data = []
    used_pressure_fallback = False
    for obs in req.observations:
        _validate_lat_lon(obs.latitude, obs.longitude)
        if not math.isfinite(obs.wind_knots) or obs.wind_knots < 0.0:
            raise HTTPException(status_code=422, detail="Observation wind_knots must be finite and non-negative.")

        wind_kt = obs.wind_knots / 1.852 if (obs.wind_unit or "").lower() in ("km/h", "kmh") else obs.wind_knots

        if obs.pressure_hpa is None:
            # Matches train_track_model.py (df['USA_PRES'].fillna(1000)) training convention
            p_val = 1000.0
            used_pressure_fallback = True
        else:
            if not math.isfinite(obs.pressure_hpa) or not (800.0 <= obs.pressure_hpa <= 1050.0):
                raise HTTPException(status_code=422, detail="Observation pressure_hpa must be finite and between 800 and 1050 hPa.")
            p_val = obs.pressure_hpa

        lat_n = obs.latitude / 30.0
        lon_n = (obs.longitude - 40.0) / 60.0
        wind_n = wind_kt / 150.0
        pres_n = (p_val - 900.0) / 150.0
        seq_data.append([lat_n, lon_n, wind_n, pres_n])

    if used_pressure_fallback:
        warnings.append("Central pressure missing in one or more inputs; applied training baseline (1000.0 hPa).")

    input_tensor = torch.tensor([seq_data], dtype=torch.float32)  # Shape: (1, 8, 4)

    try:
        result = ml_service.get_track_prediction(input_tensor)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("Inference error in TrackPredictor: %s", e)
        raise HTTPException(status_code=500, detail=f"Inference error in TrackPredictor: {str(e)}")

    pred_dt = datetime.now(timezone.utc)
    base_ts = _ensure_utc_dt(req.reference_timestamp) or obs_timestamps[-1] or pred_dt

    forecast_raw = result.get("forecast_track", [])
    forecast_points: List[TrackForecastPoint] = []

    # Exact de-normalization + latitude clamping & circular longitude wrapping
    for pt in forecast_raw:
        h = int(pt["forecast_hour"])
        real_lat = round(float(pt["latitude"]) * 30.0, 4)
        real_lon = round((float(pt["longitude"]) * 60.0) + 40.0, 4)
        while real_lon > 180.0:
            real_lon -= 360.0
        while real_lon < -180.0:
            real_lon += 360.0
        real_lat = max(-90.0, min(90.0, real_lat))

        forecast_points.append(
            TrackForecastPoint(
                lead_hours=h,
                forecast_timestamp=(base_ts + timedelta(hours=h)).isoformat(),
                latitude=real_lat,
                longitude=real_lon,
                confidence=None,
                confidence_status="UNCALIBRATED",
            )
        )

    latency_ms = int((time.perf_counter() - start_time) * 1000)
    generated_at = pred_dt.isoformat()

    persistence_status = await _persist_prediction_record(
        db=db,
        cyclone_id=req.cyclone_id,
        model_name="TrackForecasting-v1",
        pred_type="TRACK",
        pred_ts=pred_dt,
        build_children=lambda pid: [
            TrackPredictionModel(
                prediction_id=pid,
                lead_hours=pt.lead_hours,
                latitude=pt.latitude,
                longitude=pt.longitude,
                confidence=pt.confidence,
            )
            for pt in forecast_points
        ],
    )

    return TrackPredictionResponse(
        cyclone_id=req.cyclone_id,
        model=ModelStatus(
            name="TrackForecasting-v1",
            version="1.0.0",
            status="ACTIVE"
        ),
        status="PREDICTED",
        data_available=True,
        horizons_hours=[pt.lead_hours for pt in forecast_points],
        base_timestamp=base_ts.isoformat(),
        forecast=forecast_points,
        provenance="MODEL_PREDICTED",
        warnings=warnings if warnings else None,
        persistence_status=persistence_status,
        generated_at=generated_at,
        latency_ms=latency_ms
    )

@router.post("/predict/center", response_model=CenterPredictionResponse)
@router.post("/center-detection", response_model=CenterPredictionResponse)
async def predict_center(
    req: CenterPredictionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Estimates current cyclone center coordinates [latitude, longitude] using AnchoredCenterDetector.
    Requires both a valid prior observation anchor and a valid (1, 4, 128, 128) satellite image tensor.
    """
    if not ml_service.center_detector.is_loaded:
        raise HTTPException(
            status_code=503,
            detail="Anchored Center Detection model is not loaded."
        )

    start_time = time.perf_counter()
    prev_lat = req.latitude
    prev_lon = req.longitude
    dt_hours = req.delta_time_hours

    if prev_lat is not None and prev_lon is not None:
        _validate_lat_lon(prev_lat, prev_lon)

    # 1. Resolve Prior Observation from Database if not provided explicitly
    if (prev_lat is None or prev_lon is None) and req.cyclone_id:
        prior_obs = await cyclone_repo.get_latest_prior_observation(
            db=db,
            cyclone_id=req.cyclone_id,
            before_timestamp=req.current_timestamp
        )

        if prior_obs is not None:
            prev_lat = prior_obs.latitude
            prev_lon = prior_obs.longitude
            if req.current_timestamp and prior_obs.timestamp:
                curr_ts = req.current_timestamp
                prev_ts = prior_obs.timestamp
                if curr_ts.tzinfo is None and prev_ts.tzinfo is not None:
                    curr_ts = curr_ts.replace(tzinfo=timezone.utc)
                elif curr_ts.tzinfo is not None and prev_ts.tzinfo is None:
                    prev_ts = prev_ts.replace(tzinfo=timezone.utc)
                dt_calc = (curr_ts - prev_ts).total_seconds() / 3600.0
                dt_hours = max(0.1, dt_calc) if dt_hours is None else dt_hours
            elif dt_hours is None:
                dt_hours = 3.0

    # 2. First-Observation Fallback Check
    if prev_lat is None or prev_lon is None:
        latency_ms = int((time.perf_counter() - start_time) * 1000)
        msg = "No prior historical observation found for cyclone. Anchored relative center model requires an antecedent geographic coordinate."
        return CenterPredictionResponse(
            cyclone_id=req.cyclone_id,
            model=ModelStatus(
                name="AnchoredCenterDetection-v1",
                version="1.0.0",
                status="ACTIVE"
            ),
            latitude=None,
            longitude=None,
            delta_latitude=None,
            delta_longitude=None,
            previous_latitude=None,
            previous_longitude=None,
            delta_time_hours=None,
            source="FALLBACK_NO_ANCHOR",
            status="INITIAL_OBSERVATION_NO_ANCHOR",
            data_available=False,
            provenance="FALLBACK_NO_ANCHOR",
            confidence=None,
            confidence_status="UNCALIBRATED",
            reason=msg,
            generated_at=datetime.now(timezone.utc).isoformat(),
            latency_ms=latency_ms,
            warnings=[msg]
        )

    dt_final = float(dt_hours if dt_hours and dt_hours > 0 else 3.0)

    # 3. Require valid satellite imagery (do NOT fabricate an all-zero tensor)
    if req.image is None:
        latency_ms = int((time.perf_counter() - start_time) * 1000)
        msg = "Satellite image tensor was not provided; CNN center detection skipped."
        return CenterPredictionResponse(
            cyclone_id=req.cyclone_id,
            model=ModelStatus(
                name="AnchoredCenterDetection-v1",
                version="1.0.0",
                status="ACTIVE"
            ),
            latitude=None,
            longitude=None,
            delta_latitude=None,
            delta_longitude=None,
            previous_latitude=round(float(prev_lat), 4),
            previous_longitude=round(float(prev_lon), 4),
            delta_time_hours=round(dt_final, 2),
            source="IMAGE_NOT_PROVIDED",
            status="SATELLITE_UNAVAILABLE",
            data_available=False,
            provenance="SATELLITE_UNAVAILABLE",
            confidence=None,
            confidence_status="UNCALIBRATED",
            reason=msg,
            generated_at=datetime.now(timezone.utc).isoformat(),
            latency_ms=latency_ms,
            warnings=[msg],
        )

    try:
        img_tensor = torch.tensor(req.image, dtype=torch.float32)
        if img_tensor.dim() == 3:
            img_tensor = img_tensor.unsqueeze(0)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Invalid satellite image payload: {str(e)}")

    if not ml_service.center_detector.validate_image_tensor(img_tensor):
        raise HTTPException(
            status_code=422,
            detail="Invalid satellite image tensor. Expected finite float tensor of shape (1, 4, 128, 128) or (4, 128, 128) in [0.0, 1.0]."
        )

    # 4. Model Inference
    try:
        pred_result = ml_service.get_center_detection(
            image_tensor=img_tensor,
            prev_lat=float(prev_lat),
            prev_lon=float(prev_lon),
            delta_time_hours=dt_final
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("Inference error in AnchoredCenterDetector: %s", e)
        raise HTTPException(status_code=500, detail=f"Inference error in AnchoredCenterDetector: {str(e)}")

    latency_ms = int((time.perf_counter() - start_time) * 1000)
    warnings = []
    if dt_final > 24.0:
        warnings.append(f"Observation gap is large (dt = {dt_final:.1f}h exceeds 24 hours). Displacements over extended intervals exhibit higher variance.")
    elif dt_final > 12.0:
        warnings.append(f"Observation gap exceeds 12h (dt = {dt_final:.1f}h).")

    return CenterPredictionResponse(
        cyclone_id=req.cyclone_id,
        model=ModelStatus(
            name="AnchoredCenterDetection-v1",
            version="1.0.0",
            status="ACTIVE"
        ),
        latitude=pred_result["predicted_latitude"],
        longitude=pred_result["predicted_longitude"],
        delta_latitude=pred_result["delta_latitude"],
        delta_longitude=pred_result["delta_longitude"],
        previous_latitude=round(float(prev_lat), 4),
        previous_longitude=round(float(prev_lon), 4),
        delta_time_hours=round(dt_final, 2),
        source="MODEL_PREDICTED_ANCHORED",
        status="PREDICTED",
        data_available=True,
        provenance="CUSTOM_TENSOR_INPUT",
        confidence=None,
        confidence_status="UNCALIBRATED",
        generated_at=datetime.now(timezone.utc).isoformat(),
        latency_ms=latency_ms,
        warnings=warnings if warnings else None
    )


@router.post("/forecast", response_model=UnifiedForecastResponse)
@router.post("/orchestrate", response_model=UnifiedForecastResponse)
async def unified_cyclone_forecast(
    req: UnifiedForecastRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Unified Cyclone Intelligence Orchestration Pipeline (Phase 4.7B).
    
    Coordinates the four independent PyTorch models:
    1. AnchoredCenterDetector (relative displacement with prior anchor & satellite tensor)
    2. IntensityEstimator (wind speed & IMD storm categorization)
    3. RIPredictor (24h rapid intensification risk probability)
    4. TrackPredictor (LSTM 48h trajectory sequence forecasting)
    
    Features:
    - Retains independent execution safety & isolated failure boundaries.
    - Strict provenance tagging across all model predictions and database observations.
    - Zero data fabrication; explicit FALLBACK_NO_ANCHOR and warning propagation.
    """
    return await orchestrator_service.generate_unified_forecast(db=db, req=req)


@router.post("/satellite/upload")
async def upload_satellite_product(
    file: UploadFile = File(...)
):
    """
    Accepts and validates an official INSAT-3DS L1B Standard HDF5 satellite product (.h5).
    Reuses the existing MOSDAC HDF5 parser validation logic.
    Saves atomically to backend/data/raw/satellite_uploads/.
    """
    import os
    import shutil
    import hashlib
    from app.satellite.mosdac_acquisition import mosdac_acquisition_adapter

    filename = file.filename or "unknown.h5"
    if not (filename.lower().endswith(".h5") or filename.lower().endswith(".hdf5")):
        raise HTTPException(
            status_code=400,
            detail="Invalid file format. Only INSAT-3DS L1B Standard HDF5 files (.h5, .hdf5) are supported."
        )

    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    upload_dir = os.path.join(base_dir, "data", "raw", "satellite_uploads")
    os.makedirs(upload_dir, exist_ok=True)

    import gc

    safe_name = os.path.basename(filename)
    target_path = os.path.join(upload_dir, safe_name)

    sha256 = hashlib.sha256()
    size_bytes = 0

    try:
        with open(target_path, "wb") as f:
            while chunk := file.file.read(1024 * 1024):
                size_bytes += len(chunk)
                if size_bytes > 500 * 1024 * 1024:
                    raise HTTPException(status_code=413, detail="File exceeds maximum allowed size (500 MB).")
                sha256.update(chunk)
                f.write(chunk)

        if size_bytes == 0:
            if os.path.exists(target_path):
                os.remove(target_path)
            raise HTTPException(status_code=400, detail="Uploaded file is empty (0 bytes).")

        # Validate genuine HDF5 & INSAT-3DS datasets using existing validator
        is_valid, info, val_warnings = mosdac_acquisition_adapter.validate_hdf5_product(target_path)
        gc.collect()

        if not is_valid:
            if os.path.exists(target_path):
                try:
                    os.remove(target_path)
                except Exception:
                    pass
            err_msg = info.get("error", "Invalid HDF5 satellite product.")
            raise HTTPException(status_code=400, detail=f"HDF5 validation failed: {err_msg}")

        file_sha256 = sha256.hexdigest()
        relative_path = os.path.relpath(target_path, os.path.join(base_dir, "data", "raw"))

        return {
            "valid": True,
            "filename": safe_name,
            "file_path": relative_path,
            "file_size_bytes": size_bytes,
            "sha256": file_sha256,
            "satellite": info.get("satellite", "INSAT-3DS"),
            "sensor": info.get("sensor", "IMAGER"),
            "product": info.get("product", "L1B Standard"),
            "product_type": info.get("product_type", "Full Disk L1B"),
            "observation_timestamp_utc": info.get("observation_timestamp_utc"),
            "channels": {
                "IR": "AVAILABLE",
                "WV": "AVAILABLE",
                "VIS": "AVAILABLE",
                "PMW": "ZERO_FILLED"
            },
            "datasets_found": [
                "/IMG_TIR1",
                "/IMG_WV",
                "/IMG_VIS",
                "/Latitude",
                "/Longitude"
            ],
            "calibrations_found": info.get("calibrations_found", []),
            "provenance": "UPLOADED_MOSDAC_INSAT3DS",
            "warnings": val_warnings
        }

    except HTTPException:
        raise
    except Exception as e:
        gc.collect()
        if os.path.exists(target_path):
            try:
                os.remove(target_path)
            except Exception:
                pass
        raise HTTPException(status_code=500, detail=f"Upload processing failed: {str(e)}")



