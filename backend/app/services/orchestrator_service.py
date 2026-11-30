import os
import time
import math
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any, Tuple
import torch
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Ensure SQLAlchemy model mappers are fully registered
import app.models.registry
import app.models.cyclone
import app.models.prediction

from app.core.logging import logger
from app.models.prediction import PredictionModel, TrackPredictionModel, IntensityPredictionModel, RIPredictionModel
from app.models.registry import ModelRegistryModel
from app.repositories.cyclone import cyclone as cyclone_repo
from app.ml.service import ml_service
from app.satellite.hdf5_parser import real_mosdac_parser
from app.satellite.adapter import satellite_adapter, SatelliteCropRequest
from app.schemas.ml import (
    ModelStatus,
    CenterPredictionResponse,
    IntensityPredictionResponse,
    RIPredictionResponse,
    TrackPredictionResponse,
    TrackForecastPoint
)
from app.schemas.orchestrator import (
    UnifiedForecastRequest,
    UnifiedForecastResponse,
    UnifiedForecastMetadata
)

_KNOTS_SOURCE_TOKENS = ("IBTRACS", "JTWC", "NOAA", "USA_WIND", "KNOT", "KT")


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _wind_to_knots(value: Optional[float], source: Optional[str]) -> Optional[float]:
    """
    Convert database observation wind speed to knots using explicit source metadata,
    never guessing units from numerical magnitude.
    """
    if value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(numeric) or numeric < 0.0:
        return None
    src_upper = (source or "").upper()
    if any(token in src_upper for token in _KNOTS_SOURCE_TOKENS):
        return numeric
    # IMD / MOSDAC / CycloneResponse database observations are stored in km/h
    return numeric / 1.852

def _resolve_safe_satellite_path(file_path: Optional[str]) -> str:
    """
    Safely resolves and validates a satellite file path to prevent arbitrary filesystem access.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    default_sample = os.path.normpath(
        os.path.join(base_dir, "data", "raw", "satellite samples", "3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5")
    )
    if not os.path.exists(default_sample):
        alt_sample = os.path.normpath(
            os.path.join(base_dir, "data", "raw", "satellite_samples", "3SIMG_25SEP2026_2330_L1B_STD_V01R00.h5")
        )
        if os.path.exists(alt_sample):
            default_sample = alt_sample

    if not file_path:
        return default_sample

    norm = os.path.normpath(file_path)
    allowed_root = os.path.normpath(os.path.join(base_dir, "data", "raw"))

    if not os.path.isabs(norm):
        candidate = os.path.normpath(os.path.join(base_dir, norm))
        if candidate.startswith(allowed_root) and os.path.exists(candidate):
            norm = candidate
        else:
            candidate_raw = os.path.normpath(os.path.join(allowed_root, norm))
            if candidate_raw.startswith(allowed_root):
                norm = candidate_raw
            else:
                norm = candidate

    if not norm.startswith(allowed_root):
        raise ValueError(f"Access denied: Satellite file path must reside within '{allowed_root}'. Provided: {file_path}")

    if not (norm.lower().endswith(".h5") or norm.lower().endswith(".hdf5")):
        raise ValueError("Invalid file format: Satellite file must have .h5 or .hdf5 extension.")

    if not os.path.exists(norm):
        raise FileNotFoundError(f"Satellite product file not found: {norm}")

    return norm

class CycloneIntelligenceOrchestrator:
    """
    Centralized orchestration service coordinating the 4 independent PyTorch ML models
    and real MOSDAC satellite products into a unified multi-modal cyclone intelligence pipeline.
    
    Principles:
    - Zero modification to existing model architectures or weights.
    - Zero fabrication of unobserved ground-truth data.
    - Strict isolation: Predicted Center is NEVER injected into Track LSTM historical sequences.
    - Explicit provenance tracking across all model components.
    - Graceful per-component fallback and comprehensive warning propagation.
    """

    async def generate_unified_forecast(
        self,
        db: AsyncSession,
        req: UnifiedForecastRequest
    ) -> UnifiedForecastResponse:
        start_time = time.perf_counter()
        warnings: List[str] = []
        provenance: Dict[str, str] = {}
        models_invoked: List[str] = []

        # -------------------------------------------------------------------------
        # 1. Retrieve Cyclone & Verified Historical Observations from Database
        # -------------------------------------------------------------------------
        try:
            cyclone_record = await cyclone_repo.get_with_observations(db, req.cyclone_id)
        except Exception as e:
            logger.error(f"Error querying cyclone record: {e}")
            cyclone_record = None

        raw_observations = cyclone_record.observations if (cyclone_record and cyclone_record.observations) else []
        
        # Filter valid geographic observations
        valid_observations = []
        for o in raw_observations:
            if o.latitude is not None and o.longitude is not None:
                if -90.0 <= o.latitude <= 90.0 and -180.0 <= o.longitude <= 180.0:
                    if not (math.isnan(o.latitude) or math.isnan(o.longitude)):
                        valid_observations.append(o)

        valid_observations.sort(key=lambda x: _ensure_utc(x.timestamp))

        is_satellite_req = bool(
            req.satellite_source in ["REAL_MOSDAC_FILE", "REAL_MOSDAC_INSAT3DS", "OFFLINE_REAL_SATELLITE", "UPLOADED_MOSDAC_INSAT3DS", "UPLOAD_PRODUCT", "SYNTHETIC_TEST_FIXTURE"]
            or req.satellite_file_path
            or req.image is not None
        )

        # Determine target evaluation timestamp
        if req.current_timestamp is not None:
            curr_time = _ensure_utc(req.current_timestamp)
        elif is_satellite_req:
            curr_time = datetime.now(timezone.utc)
        elif valid_observations:
            curr_time = _ensure_utc(valid_observations[-1].timestamp)
        else:
            curr_time = datetime.now(timezone.utc)

        # Partition observations: prior (strictly < curr_time) and current/past (<= curr_time)
        prior_observations = []
        up_to_current_observations = []
        for obs in valid_observations:
            obs_ts = _ensure_utc(obs.timestamp)
            if obs_ts < curr_time:
                prior_observations.append(obs)
            if obs_ts <= curr_time:
                up_to_current_observations.append(obs)

        # Baseline Current Observation (from request overrides or latest observation <= curr_time)
        current_obs = up_to_current_observations[-1] if up_to_current_observations else (valid_observations[-1] if valid_observations else None)
        
        curr_lat = req.latitude if req.latitude is not None else (current_obs.latitude if current_obs else None)
        curr_lon = req.longitude if req.longitude is not None else (current_obs.longitude if current_obs else None)
        if curr_lat is not None and (not math.isfinite(curr_lat) or not (-90.0 <= curr_lat <= 90.0)):
            warnings.append("Invalid baseline latitude provided; ignoring out-of-range value.")
            curr_lat = None
        if curr_lon is not None and (not math.isfinite(curr_lon) or not (-180.0 <= curr_lon <= 180.0)):
            warnings.append("Invalid baseline longitude provided; ignoring out-of-range value.")
            curr_lon = None

        # Determine wind speed in knots honestly (NO fabricated 45 kt fallback)
        curr_wind_knots: Optional[float] = None
        if req.wind_knots is not None:
            if math.isfinite(req.wind_knots) and req.wind_knots >= 0.0:
                curr_wind_knots = float(req.wind_knots)
            else:
                warnings.append("Invalid request wind_knots provided; wind speed treated as unavailable.")
        elif current_obs is not None and current_obs.maximum_wind is not None:
            curr_wind_knots = _wind_to_knots(current_obs.maximum_wind, current_obs.source)

        provenance["baseline_data"] = "REQUEST_OVERRIDE" if (req.latitude is not None and req.longitude is not None) else ("DATABASE_OBSERVED" if current_obs else "NO_OBSERVATIONS")

        # -------------------------------------------------------------------------
        # 2. Anchored Center Detection Pipeline (with Real MOSDAC Satellite Support)
        # -------------------------------------------------------------------------
        center_response, satellite_obs = await self._run_center_detection(
            db=db,
            req=req,
            prior_observations=prior_observations,
            up_to_current_observations=up_to_current_observations,
            valid_observations=valid_observations,
            curr_time=curr_time,
            warnings=warnings,
            models_invoked=models_invoked,
            provenance=provenance
        )
        if "center" not in provenance:
            provenance["center"] = center_response.source

        # -------------------------------------------------------------------------
        # 3. Intensity Estimation Pipeline
        # -------------------------------------------------------------------------
        intensity_response = self._run_intensity_estimation(
            req=req,
            curr_lat=curr_lat,
            curr_lon=curr_lon,
            curr_time=curr_time,
            warnings=warnings,
            models_invoked=models_invoked,
            provenance=provenance
        )

        # -------------------------------------------------------------------------
        # 4. Rapid Intensification (RI) Pipeline
        # -------------------------------------------------------------------------
        ri_response = self._run_ri_prediction(
            req=req,
            curr_lat=curr_lat,
            curr_lon=curr_lon,
            curr_wind_knots=curr_wind_knots,
            curr_time=curr_time,
            warnings=warnings,
            models_invoked=models_invoked,
            provenance=provenance
        )

        # -------------------------------------------------------------------------
        # 5. Track Forecasting Pipeline (LSTM)
        # -------------------------------------------------------------------------
        track_response = self._run_track_prediction(
            req=req,
            up_to_current_observations=up_to_current_observations,
            warnings=warnings,
            models_invoked=models_invoked,
            provenance=provenance
        )

        # -------------------------------------------------------------------------
        # 6. Persist Forecasts to Database (if cyclone exists) with proper rollback
        # -------------------------------------------------------------------------
        persistence_status = await self._persist_unified_predictions(
            db=db,
            cyclone_record=cyclone_record,
            eval_time=curr_time,
            intensity_response=intensity_response,
            ri_response=ri_response,
            track_response=track_response,
            warnings=warnings,
        )

        # -------------------------------------------------------------------------
        # 7. Metadata & Final Unified State Assembly
        # -------------------------------------------------------------------------
        total_latency_ms = int((time.perf_counter() - start_time) * 1000)
        metadata = UnifiedForecastMetadata(
            evaluation_timestamp=curr_time.isoformat(),
            models_invoked=models_invoked,
            total_latency_ms=total_latency_ms,
            observation_count=len(valid_observations),
            active_cyclone=bool(cyclone_record.is_active if cyclone_record else False),
            satellite_source=provenance.get("satellite", "UNAVAILABLE"),
            persistence_status=persistence_status,
        )

        return UnifiedForecastResponse(
            cyclone_id=req.cyclone_id,
            timestamp=curr_time.isoformat(),
            center=center_response,
            intensity=intensity_response,
            rapid_intensification=ri_response,
            track_forecast=track_response,
            satellite_observation=satellite_obs,
            metadata=metadata,
            provenance=provenance,
            warnings=warnings
        )

    async def _run_center_detection(
        self,
        db: AsyncSession,
        req: UnifiedForecastRequest,
        prior_observations: List[Any],
        up_to_current_observations: List[Any],
        valid_observations: List[Any],
        curr_time: datetime,
        warnings: List[str],
        models_invoked: List[str],
        provenance: Dict[str, str]
    ) -> Tuple[CenterPredictionResponse, Optional[Dict[str, Any]]]:
        c_start = time.perf_counter()
        satellite_observation: Optional[Dict[str, Any]] = None
        
        if not ml_service.center_detector.is_loaded:
            warnings.append("AnchoredCenterDetector is not loaded in memory.")
            provenance["satellite"] = "UNAVAILABLE"
            provenance["center"] = "MODEL_UNAVAILABLE"
            return CenterPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="AnchoredCenterDetection-v1", version="1.0.0", status="UNAVAILABLE"),
                source="MODEL_UNAVAILABLE",
                status="SATELLITE_UNAVAILABLE",
                data_available=False,
                provenance="MODEL_UNAVAILABLE",
                confidence=None,
                confidence_status="UNAVAILABLE",
                reason="AnchoredCenterDetector model weights are not loaded.",
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=0,
                warnings=["Model unavailable"]
            ), None

        # Resolve prior observation
        prior_obs = prior_observations[-1] if prior_observations else None
        
        # When evaluating without an explicit historical timestamp, the latest DB observation is prior to the live run
        if prior_obs is None and req.current_timestamp is None and valid_observations:
            prior_obs = valid_observations[-1]

        if prior_obs is None:
            # Try repository fallback strictly before curr_time
            prior_obs = await cyclone_repo.get_latest_prior_observation(
                db=db,
                cyclone_id=req.cyclone_id,
                before_timestamp=curr_time
            )

        # -------------------------------------------------------------------------
        # Resolve Satellite Imagery Tensor (Real MOSDAC HDF5, Fixture, or Custom)
        # -------------------------------------------------------------------------
        is_uploaded = (
            req.satellite_source in ["UPLOADED_MOSDAC_INSAT3DS", "UPLOAD_PRODUCT"]
            or (req.satellite_file_path is not None and "upload" in str(req.satellite_file_path).lower())
        )
        is_real_mosdac = (
            req.satellite_source in ["REAL_MOSDAC_FILE", "REAL_MOSDAC_INSAT3DS", "OFFLINE_REAL_SATELLITE", "UPLOADED_MOSDAC_INSAT3DS", "UPLOAD_PRODUCT"]
            or (req.satellite_file_path is not None)
        )
        is_synthetic = (req.satellite_source == "SYNTHETIC_TEST_FIXTURE")

        has_anchor = (prior_obs is not None and prior_obs.latitude is not None and prior_obs.longitude is not None)

        if not has_anchor:
            c_latency = int((time.perf_counter() - c_start) * 1000)
            msg = "No prior historical observation found for cyclone. Anchored relative center model requires an antecedent geographic coordinate."
            warnings.append(msg)
            if is_real_mosdac:
                provenance["satellite"] = "UNAVAILABLE_NO_ANCHOR"
            else:
                provenance["satellite"] = "UNAVAILABLE"
            provenance["center"] = "FALLBACK_NO_ANCHOR"

            return CenterPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="AnchoredCenterDetection-v1", version="1.0.0", status="ACTIVE"),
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
                latency_ms=c_latency,
                warnings=[msg]
            ), None

        # Prior anchor exists
        prev_lat = float(prior_obs.latitude)
        prev_lon = float(prior_obs.longitude)
        prev_ts = _ensure_utc(prior_obs.timestamp)
        dt_hours = max(0.1, (curr_time - prev_ts).total_seconds() / 3600.0)

        # Check time gap warnings regardless of satellite availability
        center_warnings = []
        if dt_hours > 24.0:
            w = f"Observation gap is large (dt = {dt_hours:.1f}h exceeds 24 hours). Displacements over extended intervals exhibit higher variance."
            warnings.append(w)
            center_warnings.append(w)
        elif dt_hours > 12.0:
            w = f"Observation gap exceeds 12h (dt = {dt_hours:.1f}h)."
            warnings.append(w)
            center_warnings.append(w)

        # Skip CNN inference honestly if no satellite imagery / product was supplied
        if not is_real_mosdac and not is_synthetic and req.image is None:
            c_latency = int((time.perf_counter() - c_start) * 1000)
            msg = "No satellite product or image tensor provided; CNN center detection skipped."
            warnings.append(msg)
            center_warnings.append(msg)
            provenance["satellite"] = "UNAVAILABLE"
            provenance["center"] = "SATELLITE_UNAVAILABLE"
            return CenterPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="AnchoredCenterDetection-v1", version="1.0.0", status="ACTIVE"),
                latitude=None,
                longitude=None,
                delta_latitude=None,
                delta_longitude=None,
                previous_latitude=round(prev_lat, 4),
                previous_longitude=round(prev_lon, 4),
                delta_time_hours=round(dt_hours, 2),
                source="IMAGE_NOT_PROVIDED",
                status="SATELLITE_UNAVAILABLE",
                data_available=False,
                provenance="SATELLITE_UNAVAILABLE",
                confidence=None,
                confidence_status="UNCALIBRATED",
                reason=msg,
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=c_latency,
                warnings=center_warnings,
            ), None

        img_tensor: Optional[torch.Tensor] = None

        if is_real_mosdac:
            try:
                resolved_path = _resolve_safe_satellite_path(req.satellite_file_path)
                crop_req = SatelliteCropRequest(
                    anchor_latitude=prev_lat,
                    anchor_longitude=prev_lon,
                    crop_size_km=req.crop_size_km or 500.0,
                    source="INSAT-3DS_IMAGER"
                )
                parse_result = real_mosdac_parser.parse_file(
                    file_path=resolved_path,
                    request=crop_req,
                    compute_sha256=True
                )
                img_tensor = parse_result.tensor

                if not ml_service.center_detector.validate_image_tensor(img_tensor):
                    raise ValueError(
                        f"Real satellite tensor failed contract validation (shape={getattr(img_tensor, 'shape', None)})."
                    )

                provenance["satellite"] = "UPLOADED_MOSDAC_INSAT3DS" if is_uploaded else "REAL_MOSDAC_INSAT3DS"
                provenance["pmw"] = "ZERO_FILLED"
                satellite_observation = parse_result.output_contract.model_dump()
                if is_uploaded and satellite_observation:
                    satellite_observation["provenance"] = "UPLOADED_MOSDAC_INSAT3DS"
                    if "metadata" in satellite_observation and isinstance(satellite_observation["metadata"], dict):
                        satellite_observation["metadata"]["provenance"] = "UPLOADED_MOSDAC_INSAT3DS"

                for pw in parse_result.warnings:
                    if pw not in warnings:
                        warnings.append(pw)
                    if pw not in center_warnings:
                        center_warnings.append(pw)

            except Exception as e:
                logger.exception("Failed to process real MOSDAC satellite product: %s", e)
                err_msg = f"Real MOSDAC satellite product processing failed: {str(e)}"
                warnings.append(err_msg)
                center_warnings.append(err_msg)
                provenance["satellite"] = "ERROR_UNAVAILABLE"
                provenance["center"] = "SATELLITE_UNAVAILABLE"
                return CenterPredictionResponse(
                    cyclone_id=req.cyclone_id,
                    model=ModelStatus(name="AnchoredCenterDetection-v1", version="1.0.0", status="ACTIVE"),
                    latitude=None,
                    longitude=None,
                    delta_latitude=None,
                    delta_longitude=None,
                    previous_latitude=round(prev_lat, 4),
                    previous_longitude=round(prev_lon, 4),
                    delta_time_hours=round(dt_hours, 2),
                    source="SATELLITE_PARSE_ERROR",
                    status="SATELLITE_UNAVAILABLE",
                    data_available=False,
                    provenance="SATELLITE_PARSE_ERROR",
                    confidence=None,
                    confidence_status="UNCALIBRATED",
                    reason=err_msg,
                    generated_at=datetime.now(timezone.utc).isoformat(),
                    latency_ms=int((time.perf_counter() - c_start) * 1000),
                    warnings=center_warnings,
                ), None

        elif is_synthetic:
            try:
                channels, meta = satellite_adapter.create_deterministic_test_fixture(
                    anchor_lat=prev_lat,
                    anchor_lon=prev_lon
                )
                crop_req = SatelliteCropRequest(
                    anchor_latitude=prev_lat,
                    anchor_longitude=prev_lon,
                    crop_size_km=req.crop_size_km or 500.0,
                    source="SYNTHETIC_TEST_FIXTURE"
                )
                img_tensor, out_contract = satellite_adapter.process_raw_channels(
                    channels_dict=channels,
                    request=crop_req,
                    source_metadata=meta,
                    is_demo=True
                )
                provenance["satellite"] = "TEST_DEMO_FIXTURE_PROCESSED"
                provenance["pmw"] = "ZERO_FILLED"
                satellite_observation = out_contract.model_dump()
            except Exception as e:
                logger.exception("Synthetic fixture processing failed: %s", e)
                err_msg = f"Synthetic satellite fixture failed: {str(e)}"
                warnings.append(err_msg)
                provenance["satellite"] = "ERROR_UNAVAILABLE"
                provenance["center"] = "SATELLITE_UNAVAILABLE"
                return CenterPredictionResponse(
                    cyclone_id=req.cyclone_id,
                    model=ModelStatus(name="AnchoredCenterDetection-v1", version="1.0.0", status="ACTIVE"),
                    latitude=None,
                    longitude=None,
                    previous_latitude=round(prev_lat, 4),
                    previous_longitude=round(prev_lon, 4),
                    delta_time_hours=round(dt_hours, 2),
                    source="SATELLITE_PARSE_ERROR",
                    status="SATELLITE_UNAVAILABLE",
                    data_available=False,
                    provenance="SATELLITE_PARSE_ERROR",
                    confidence=None,
                    confidence_status="UNCALIBRATED",
                    reason=err_msg,
                    generated_at=datetime.now(timezone.utc).isoformat(),
                    latency_ms=int((time.perf_counter() - c_start) * 1000),
                    warnings=[err_msg],
                ), None

        elif req.image is not None:
            try:
                img_tensor = torch.tensor(req.image, dtype=torch.float32)
                if img_tensor.dim() == 3:
                    img_tensor = img_tensor.unsqueeze(0)
                if not ml_service.center_detector.validate_image_tensor(img_tensor):
                    raise ValueError(
                        "Invalid satellite image tensor. Expected finite float tensor of shape (1, 4, 128, 128) in [0.0, 1.0]."
                    )
                provenance["satellite"] = "CUSTOM_TENSOR_INPUT"
            except Exception as e:
                err_msg = f"Invalid satellite tensor input: {str(e)}"
                warnings.append(err_msg)
                provenance["satellite"] = "INVALID_INPUT"
                provenance["center"] = "INVALID_SATELLITE_INPUT"
                return CenterPredictionResponse(
                    cyclone_id=req.cyclone_id,
                    model=ModelStatus(name="AnchoredCenterDetection-v1", version="1.0.0", status="ACTIVE"),
                    latitude=None,
                    longitude=None,
                    previous_latitude=round(prev_lat, 4),
                    previous_longitude=round(prev_lon, 4),
                    delta_time_hours=round(dt_hours, 2),
                    source="INVALID_SATELLITE_INPUT",
                    status="INVALID_SATELLITE_INPUT",
                    data_available=False,
                    provenance="INVALID_SATELLITE_INPUT",
                    confidence=None,
                    confidence_status="UNCALIBRATED",
                    reason=err_msg,
                    generated_at=datetime.now(timezone.utc).isoformat(),
                    latency_ms=int((time.perf_counter() - c_start) * 1000),
                    warnings=[err_msg],
                ), None

        try:
            pred_result = ml_service.get_center_detection(
                image_tensor=img_tensor,
                prev_lat=prev_lat,
                prev_lon=prev_lon,
                delta_time_hours=float(dt_hours)
            )
            models_invoked.append("AnchoredCenterDetection-v1")
            c_latency = int((time.perf_counter() - c_start) * 1000)
            provenance["center"] = "MODEL_PREDICTED_ANCHORED"

            return CenterPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="AnchoredCenterDetection-v1", version="1.0.0", status="ACTIVE"),
                latitude=pred_result["predicted_latitude"],
                longitude=pred_result["predicted_longitude"],
                delta_latitude=pred_result["delta_latitude"],
                delta_longitude=pred_result["delta_longitude"],
                previous_latitude=round(prev_lat, 4),
                previous_longitude=round(prev_lon, 4),
                delta_time_hours=round(dt_hours, 2),
                source="MODEL_PREDICTED_ANCHORED",
                status="PREDICTED",
                data_available=True,
                provenance=provenance.get("satellite", "MODEL_PREDICTED_ANCHORED"),
                confidence=None,
                confidence_status="UNCALIBRATED",
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=c_latency,
                warnings=center_warnings if center_warnings else None
            ), satellite_observation
        except Exception as e:
            logger.exception("Error in AnchoredCenterDetector: %s", e)
            warnings.append(f"AnchoredCenterDetector failed: {str(e)}")
            provenance["center"] = "INFERENCE_ERROR"
            return CenterPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="AnchoredCenterDetection-v1", version="1.0.0", status="ACTIVE"),
                source="INFERENCE_ERROR",
                status="ERROR",
                data_available=False,
                provenance="INFERENCE_ERROR",
                confidence=None,
                confidence_status="UNAVAILABLE",
                reason=str(e),
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=int((time.perf_counter() - c_start) * 1000),
                warnings=[str(e)]
            ), satellite_observation

    def _run_intensity_estimation(
        self,
        req: UnifiedForecastRequest,
        curr_lat: Optional[float],
        curr_lon: Optional[float],
        curr_time: datetime,
        warnings: List[str],
        models_invoked: List[str],
        provenance: Dict[str, str]
    ) -> Optional[IntensityPredictionResponse]:
        if not ml_service.intensity_estimator.is_loaded:
            warnings.append("IntensityEstimator is not loaded in memory.")
            provenance["intensity"] = "UNAVAILABLE"
            return None

        if curr_lat is None or curr_lon is None:
            warnings.append("Intensity prediction skipped: baseline coordinates unavailable.")
            provenance["intensity"] = "UNAVAILABLE"
            return None

        i_start = time.perf_counter()
        lat_n = curr_lat / 30.0
        lon_n = (curr_lon - 40.0) / 60.0
        year_n = (curr_time.year - 1990.0) / 33.0
        month_n = curr_time.month / 12.0

        input_tensor = torch.tensor([[lat_n, lon_n, year_n, month_n]], dtype=torch.float32)

        try:
            result = ml_service.get_intensity_estimation(input_tensor)
            models_invoked.append("IntensityEstimation-v1")
            wind_knots = float(result["maximum_wind_knots"])
            wind_kmh = float(result["maximum_wind_kmh"])
            category = result["category"]
            i_latency = int((time.perf_counter() - i_start) * 1000)
            provenance["intensity"] = "MODEL_PREDICTED"

            return IntensityPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="IntensityEstimation-v1", version="1.0.0", status="ACTIVE"),
                status="PREDICTED",
                data_available=True,
                maximum_sustained_wind_kmh=wind_kmh,
                maximum_sustained_wind_knots=wind_knots,
                wind_unit="km/h",
                central_pressure_hpa=None,
                classification=category,
                confidence=None,
                confidence_status="UNCALIBRATED",
                provenance="MODEL_PREDICTED",
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=i_latency
            )
        except Exception as e:
            logger.exception("Error in IntensityEstimator: %s", e)
            warnings.append(f"IntensityEstimator failed: {str(e)}")
            provenance["intensity"] = "ERROR"
            return None

    def _run_ri_prediction(
        self,
        req: UnifiedForecastRequest,
        curr_lat: Optional[float],
        curr_lon: Optional[float],
        curr_wind_knots: Optional[float],
        curr_time: datetime,
        warnings: List[str],
        models_invoked: List[str],
        provenance: Dict[str, str]
    ) -> Optional[RIPredictionResponse]:
        if not ml_service.ri_predictor.is_loaded:
            warnings.append("RIPredictor is not loaded in memory.")
            provenance["rapid_intensification"] = "UNAVAILABLE"
            return None

        if curr_lat is None or curr_lon is None:
            warnings.append("RI prediction skipped: baseline coordinates unavailable.")
            provenance["rapid_intensification"] = "UNAVAILABLE"
            return None

        if curr_wind_knots is None or not math.isfinite(curr_wind_knots) or curr_wind_knots < 0.0:
            warnings.append("RI prediction skipped: observed wind speed is unavailable (refusing fabricated fallback).")
            provenance["rapid_intensification"] = "MISSING_WIND_SPEED"
            return None

        ri_start = time.perf_counter()
        lat_n = curr_lat / 30.0
        lon_n = (curr_lon - 40.0) / 60.0
        wind_n = curr_wind_knots / 150.0
        month_n = curr_time.month / 12.0

        input_tensor = torch.tensor([[lat_n, lon_n, wind_n, month_n]], dtype=torch.float32)

        try:
            result = ml_service.get_rapid_intensification(input_tensor)
            models_invoked.append("RIPrediction-v1")
            cal_prob = float(result["calibrated_probability"])
            raw_prob = float(result["raw_probability"])
            thresh = float(result["decision_threshold"])
            is_ri = bool(result["is_ri_expected"])
            classification = "Rapid Intensification Expected" if is_ri else "No Rapid Intensification"
            ri_latency = int((time.perf_counter() - ri_start) * 1000)
            provenance["rapid_intensification"] = "MODEL_PREDICTED"

            return RIPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="RIPrediction-v1", version="1.0.0", status="ACTIVE"),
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
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=ri_latency
            )
        except Exception as e:
            logger.exception("Error in RIPredictor: %s", e)
            warnings.append(f"RIPredictor failed: {str(e)}")
            provenance["rapid_intensification"] = "ERROR"
            return None

    def _run_track_prediction(
        self,
        req: UnifiedForecastRequest,
        up_to_current_observations: List[Any],
        warnings: List[str],
        models_invoked: List[str],
        provenance: Dict[str, str]
    ) -> Optional[TrackPredictionResponse]:
        if not ml_service.track_predictor.is_loaded:
            warnings.append("TrackPredictor is not loaded in memory.")
            provenance["track_forecast"] = "UNAVAILABLE"
            return None

        # Track model strictly expects 8 sequential 3-hourly historical observations (24h history)
        if len(up_to_current_observations) < 8:
            w = f"Track forecasting requires 8 historical sequential 3-hourly observations. Found {len(up_to_current_observations)} verified observations."
            warnings.append(w)
            provenance["track_forecast"] = "INSUFFICIENT_OBSERVATIONS"
            return None

        t_start = time.perf_counter()
        seq_obs = up_to_current_observations[-8:]

        # Validate 3-hourly temporal cadence across all 8 observations
        timestamps = [_ensure_utc(obs.timestamp) for obs in seq_obs]
        if any(ts is None for ts in timestamps):
            warnings.append("Track prediction skipped: one or more historical observations lack timestamps.")
            provenance["track_forecast"] = "INVALID_OBSERVATION_TIMESTAMPS"
            return None

        gaps_hours = [
            (timestamps[i] - timestamps[i - 1]).total_seconds() / 3600.0
            for i in range(1, len(timestamps))
        ]
        if any(g <= 0.0 or abs(g - 3.0) > 1.0 for g in gaps_hours):
            gaps_str = ", ".join(f"{g:.2f}h" for g in gaps_hours)
            warnings.append(
                f"Track prediction unavailable: observation intervals [{gaps_str}] do not match the required 3-hourly cadence (2.0h-4.0h per step)."
            )
            provenance["track_forecast"] = "IRREGULAR_OBSERVATION_INTERVALS"
            return None

        seq_data = []
        used_pressure_fallback = False
        for obs in seq_obs:
            if (
                obs.latitude is None
                or obs.longitude is None
                or not (math.isfinite(obs.latitude) and math.isfinite(obs.longitude))
                or not (-90.0 <= obs.latitude <= 90.0)
                or not (-180.0 <= obs.longitude <= 180.0)
            ):
                warnings.append("Track prediction skipped: invalid coordinates in 8-step observation window.")
                provenance["track_forecast"] = "INVALID_OBSERVATION_DATA"
                return None

            w_knots = _wind_to_knots(obs.maximum_wind, obs.source)
            if w_knots is None:
                warnings.append("Track prediction skipped: missing or invalid wind speed in 8-step observation window.")
                provenance["track_forecast"] = "MISSING_WIND_SPEED"
                return None

            if obs.central_pressure is None:
                # Matches train_track_model.py (df['USA_PRES'].fillna(1000)) training convention
                p_val = 1000.0
                used_pressure_fallback = True
            else:
                p_val = float(obs.central_pressure)
                if not math.isfinite(p_val) or not (800.0 <= p_val <= 1050.0):
                    warnings.append("Track prediction skipped: invalid central_pressure in 8-step observation window.")
                    provenance["track_forecast"] = "INVALID_OBSERVATION_DATA"
                    return None

            lat_n = obs.latitude / 30.0
            lon_n = (obs.longitude - 40.0) / 60.0
            wind_n = w_knots / 150.0
            pres_n = (p_val - 900.0) / 150.0
            seq_data.append([lat_n, lon_n, wind_n, pres_n])

        if used_pressure_fallback:
            warnings.append(
                "Central pressure missing in one or more track sequence observations; applied training baseline (1000.0 hPa)."
            )

        input_tensor = torch.tensor([seq_data], dtype=torch.float32)

        try:
            result = ml_service.get_track_prediction(input_tensor)
            models_invoked.append("TrackForecasting-v1")
            raw_track = result.get("forecast_track", [])

            base_ts = timestamps[-1]
            forecast_points = []
            for item in raw_track:
                lead_h = int(item["forecast_hour"])
                pred_lat = round(float(item["latitude"]) * 30.0, 4)
                pred_lon = round((float(item["longitude"]) * 60.0) + 40.0, 4)
                while pred_lon > 180.0:
                    pred_lon -= 360.0
                while pred_lon < -180.0:
                    pred_lon += 360.0
                pred_lat = max(-90.0, min(90.0, pred_lat))

                forecast_points.append(
                    TrackForecastPoint(
                        lead_hours=lead_h,
                        forecast_timestamp=(base_ts + timedelta(hours=lead_h)).isoformat(),
                        latitude=pred_lat,
                        longitude=pred_lon,
                        confidence=None,
                        confidence_status="UNCALIBRATED",
                    )
                )

            t_latency = int((time.perf_counter() - t_start) * 1000)
            provenance["track_forecast"] = "MODEL_PREDICTED"

            return TrackPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="TrackForecasting-v1", version="1.0.0", status="ACTIVE"),
                status="PREDICTED",
                data_available=True,
                horizons_hours=[pt.lead_hours for pt in forecast_points],
                base_timestamp=base_ts.isoformat(),
                forecast=forecast_points,
                provenance="MODEL_PREDICTED",
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=t_latency
            )
        except Exception as e:
            logger.exception("Error in TrackPredictor: %s", e)
            warnings.append(f"TrackPredictor failed: {str(e)}")
            provenance["track_forecast"] = "ERROR"
            return None

    async def _persist_unified_predictions(
        self,
        db: AsyncSession,
        cyclone_record: Any,
        eval_time: datetime,
        intensity_response: Optional[IntensityPredictionResponse],
        ri_response: Optional[RIPredictionResponse],
        track_response: Optional[TrackPredictionResponse],
        warnings: List[str],
    ) -> str:
        """
        Persist generated unified predictions atomically when the cyclone exists in DB,
        avoiding duplicate records and reporting failures explicitly.
        """
        if cyclone_record is None:
            return "SKIPPED_CYCLONE_NOT_IN_DB"

        if not any([intensity_response, ri_response, track_response]):
            return "SKIPPED_NO_PREDICTIONS"

        try:
            existing_reg = (
                await db.execute(select(ModelRegistryModel.model_name))
            ).scalars().all()
            registered_names = set(existing_reg)

            persisted_any = False

            async def _ensure_pred(model_name: str, pred_type: str) -> Optional[PredictionModel]:
                if registered_names and model_name not in registered_names:
                    return None
                dup = (
                    await db.execute(
                        select(PredictionModel).filter(
                            PredictionModel.cyclone_id == cyclone_record.id,
                            PredictionModel.model_name == model_name,
                            PredictionModel.prediction_type == pred_type,
                            PredictionModel.prediction_timestamp == eval_time,
                        )
                    )
                ).scalars().first()
                if dup is not None:
                    return None
                p = PredictionModel(
                    cyclone_id=cyclone_record.id,
                    model_name=model_name,
                    model_version="1.0.0",
                    prediction_type=pred_type,
                    prediction_timestamp=eval_time,
                )
                db.add(p)
                await db.flush()
                return p

            if intensity_response is not None and intensity_response.maximum_sustained_wind_kmh is not None:
                pred = await _ensure_pred("IntensityEstimation-v1", "INTENSITY")
                if pred is not None:
                    db.add(
                        IntensityPredictionModel(
                            prediction_id=pred.id,
                            maximum_sustained_wind_kmh=intensity_response.maximum_sustained_wind_kmh,
                            central_pressure_hpa=intensity_response.central_pressure_hpa,
                            classification=intensity_response.classification or "Unknown",
                            confidence=intensity_response.confidence,
                        )
                    )
                    persisted_any = True

            if ri_response is not None and ri_response.risk_probability is not None:
                pred = await _ensure_pred("RIPrediction-v1", "RI")
                if pred is not None:
                    db.add(
                        RIPredictionModel(
                            prediction_id=pred.id,
                            risk_probability=ri_response.risk_probability,
                            classification=ri_response.classification or "Unknown",
                            confidence=ri_response.confidence,
                        )
                    )
                    persisted_any = True

            if track_response is not None and track_response.forecast:
                pred = await _ensure_pred("TrackForecasting-v1", "TRACK")
                if pred is not None:
                    for pt in track_response.forecast:
                        db.add(
                            TrackPredictionModel(
                                prediction_id=pred.id,
                                lead_hours=pt.lead_hours,
                                latitude=pt.latitude,
                                longitude=pt.longitude,
                                confidence=pt.confidence,
                            )
                        )
                    persisted_any = True

            if persisted_any:
                await db.commit()
                return "PERSISTED"
            return "ALREADY_PERSISTED"
        except Exception as e:
            await db.rollback()
            logger.exception("Failed to persist unified predictions for cyclone '%s': %s", cyclone_record.id, e)
            warnings.append(f"Prediction database persistence failed: {str(e)}")
            return "FAILED"

orchestrator_service = CycloneIntelligenceOrchestrator()