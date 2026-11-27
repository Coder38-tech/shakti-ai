import time
from datetime import datetime, timezone
from typing import Dict, Any, List
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
import torch

from app.core.database import get_db
from app.repositories.cyclone import cyclone as cyclone_repo
from app.models.prediction import PredictionModel, TrackPredictionModel, IntensityPredictionModel, RIPredictionModel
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


@router.post("/predict/intensity", response_model=IntensityPredictionResponse)
async def predict_intensity(
    req: IntensityPredictionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Estimates cyclone maximum sustained wind speed and IMD storm category.
    Applies exact training normalization formulas:
    - Lat_N = Lat / 30.0
    - Lon_N = (Lon - 40.0) / 60.0
    - Year_N = (Year - 1990.0) / 33.0
    - Month_N = Month / 12.0
    """
    if not ml_service.intensity_estimator.is_loaded:
        raise HTTPException(
            status_code=503,
            detail="Intensity Estimation model is not loaded."
        )

    # Input validation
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
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inference error in IntensityEstimator: {str(e)}")

    wind_knots = float(result.get("maximum_wind", 0.0))
    category = result.get("category", "Unknown")
    # Convert knots to km/h for response field (1 knot = 1.852 km/h)
    max_wind_kmh = round(wind_knots * 1.852, 2)
    latency_ms = int((time.perf_counter() - start_time) * 1000)
    generated_at = datetime.now(timezone.utc).isoformat()

    # Optional DB persistence if cyclone exists in database
    try:
        cyclone_record = await cyclone_repo.get(db, req.cyclone_id)
        if cyclone_record:
            pred = PredictionModel(
                cyclone_id=req.cyclone_id,
                model_name="IntensityEstimation-v1",
                model_version="1.0.0",
                prediction_type="INTENSITY",
                prediction_timestamp=datetime.now(timezone.utc)
            )
            db.add(pred)
            await db.flush()
            intensity_pred = IntensityPredictionModel(
                prediction_id=pred.id,
                maximum_sustained_wind_kmh=max_wind_kmh,
                central_pressure_hpa=None,
                classification=category,
                confidence=0.0
            )
            db.add(intensity_pred)
            await db.commit()
    except Exception:
        pass

    return IntensityPredictionResponse(
        cyclone_id=req.cyclone_id,
        model=ModelStatus(
            name="IntensityEstimation-v1",
            version="1.0.0",
            status="ACTIVE"
        ),
        maximum_sustained_wind_kmh=max_wind_kmh,
        central_pressure_hpa=None,
        classification=category,
        confidence=0.0,
        generated_at=generated_at,
        latency_ms=latency_ms
    )

@router.post("/predict/ri", response_model=RIPredictionResponse)
async def predict_rapid_intensification(
    req: RIPredictionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Predicts probability of Rapid Intensification (>=30 knots wind increase in 24h).
    Applies exact training normalization formulas:
    - Lat_N = Lat / 30.0
    - Lon_N = (Lon - 40.0) / 60.0
    - Wind_N = Wind_knots / 150.0
    - Month_N = Month / 12.0
    """
    if not ml_service.ri_predictor.is_loaded:
        raise HTTPException(
            status_code=503,
            detail="Rapid Intensification model is not loaded."
        )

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
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inference error in RIPredictor: {str(e)}")

    prob = round(float(result.get("ri_probability", 0.0)), 4)
    is_ri = result.get("is_ri_expected", prob > 0.5)
    classification = "Rapid Intensification Expected" if is_ri else "No Rapid Intensification"
    latency_ms = int((time.perf_counter() - start_time) * 1000)
    generated_at = datetime.now(timezone.utc).isoformat()

    # Optional DB persistence if cyclone exists in database
    try:
        cyclone_record = await cyclone_repo.get(db, req.cyclone_id)
        if cyclone_record:
            pred = PredictionModel(
                cyclone_id=req.cyclone_id,
                model_name="RIPrediction-v1",
                model_version="1.0.0",
                prediction_type="RI",
                prediction_timestamp=datetime.now(timezone.utc)
            )
            db.add(pred)
            await db.flush()
            ri_pred = RIPredictionModel(
                prediction_id=pred.id,
                risk_probability=prob,
                classification=classification,
                confidence=0.0
            )
            db.add(ri_pred)
            await db.commit()
    except Exception:
        pass

    return RIPredictionResponse(
        cyclone_id=req.cyclone_id,
        model=ModelStatus(
            name="RIPrediction-v1",
            version="1.0.0",
            status="ACTIVE"
        ),
        risk_probability=prob,
        classification=classification,
        confidence=0.0,
        generated_at=generated_at,
        latency_ms=latency_ms
    )

@router.post("/predict/track", response_model=TrackPredictionResponse)
async def predict_track(
    req: TrackPredictionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Forecasts cyclone track (+3h to +48h in 16 3-hourly steps) from 8 historical observations.
    Applies exact training normalization and output de-normalization formulas:
    - Input: Lat/30, (Lon-40)/60, Wind/150, (Pres-900)/150
    - Output De-normalization: Real_Lat = PredLat_N * 30.0, Real_Lon = (PredLon_N * 60.0) + 40.0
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

    # Exact training normalization across all 8 sequence steps
    seq_data = []
    for obs in req.observations:
        lat_n = obs.latitude / 30.0
        lon_n = (obs.longitude - 40.0) / 60.0
        wind_n = obs.wind_knots / 150.0
        pres_n = (obs.pressure_hpa - 900.0) / 150.0
        seq_data.append([lat_n, lon_n, wind_n, pres_n])

    input_tensor = torch.tensor([seq_data], dtype=torch.float32)  # Shape: (1, 8, 4)

    try:
        result = ml_service.get_track_prediction(input_tensor)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inference error in TrackPredictor: {str(e)}")

    forecast_raw = result.get("forecast_track", [])
    forecast_points = []

    # Exact de-normalization to real geographic coordinates
    for pt in forecast_raw:
        h = pt["forecast_hour"]
        pred_lat_n = pt["latitude"]
        pred_lon_n = pt["longitude"]

        real_lat = round(pred_lat_n * 30.0, 4)
        real_lon = round((pred_lon_n * 60.0) + 40.0, 4)

        forecast_points.append(
            TrackForecastPoint(
                lead_hours=h,
                latitude=real_lat,
                longitude=real_lon,
                confidence=0.0
            )
        )

    latency_ms = int((time.perf_counter() - start_time) * 1000)
    generated_at = datetime.now(timezone.utc).isoformat()

    # Optional DB persistence if cyclone exists in database
    try:
        cyclone_record = await cyclone_repo.get(db, req.cyclone_id)
        if cyclone_record:
            pred = PredictionModel(
                cyclone_id=req.cyclone_id,
                model_name="TrackForecasting-v1",
                model_version="1.0.0",
                prediction_type="TRACK",
                prediction_timestamp=datetime.now(timezone.utc)
            )
            db.add(pred)
            await db.flush()
            for pt in forecast_points:
                track_pt = TrackPredictionModel(
                    prediction_id=pred.id,
                    lead_hours=pt.lead_hours,
                    latitude=pt.latitude,
                    longitude=pt.longitude,
                    confidence=pt.confidence
                )
                db.add(track_pt)
            await db.commit()
    except Exception:
        pass

    return TrackPredictionResponse(
        cyclone_id=req.cyclone_id,
        model=ModelStatus(
            name="TrackForecasting-v1",
            version="1.0.0",
            status="ACTIVE"
        ),
        forecast=forecast_points,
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
    
    Prediction Workflow:
    1. Resolves previous known observation [prev_lat, prev_lon, prev_ts] for the specified cyclone_id.
    2. Computes elapsed time interval dt = (current_ts - previous_ts).
    3. Feeds 4-channel satellite tensor and kinematic prior vector into AnchoredCenterDetector.
    4. Reconstructs geographic position with circular longitude wrapping into [-180, +180].
    5. If no prior observation exists (initial cyclogenesis), triggers explicitly marked fallback.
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
                # Normalize timezone awareness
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
            confidence=0.0,
            generated_at=datetime.now(timezone.utc).isoformat(),
            latency_ms=latency_ms,
            warnings=["No prior historical observation found for cyclone. Anchored relative center model requires an antecedent geographic coordinate."]
        )

    # 3. Construct Input Image Tensor (B, 4, 128, 128)
    if req.image is not None:
        img_tensor = torch.tensor(req.image, dtype=torch.float32)
        if img_tensor.dim() == 3:
            img_tensor = img_tensor.unsqueeze(0)
    else:
        # Default standardized multi-spectral tensor representation
        img_tensor = torch.zeros(1, 4, 128, 128, dtype=torch.float32)

    dt_final = float(dt_hours if dt_hours and dt_hours > 0 else 3.0)

    # 4. Model Inference
    try:
        pred_result = ml_service.get_center_detection(
            image_tensor=img_tensor,
            prev_lat=float(prev_lat),
            prev_lon=float(prev_lon),
            delta_time_hours=dt_final
        )
    except Exception as e:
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
        confidence=0.0,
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



