import os
import time
import math
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Tuple
import torch
from sqlalchemy.ext.asyncio import AsyncSession

# Ensure SQLAlchemy model mappers are fully registered
import app.models.registry
import app.models.cyclone
import app.models.prediction

from app.core.logging import logger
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

def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)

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
        
        # Determine wind speed in knots for models
        if req.wind_knots is not None:
            curr_wind_knots = req.wind_knots
        elif current_obs is not None and current_obs.maximum_wind is not None:
            curr_wind_knots = current_obs.maximum_wind / 1.852 if current_obs.maximum_wind > 100 else current_obs.maximum_wind
        else:
            curr_wind_knots = 45.0  # standard baseline depression wind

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
        # 6. Metadata & Final Unified State Assembly
        # -------------------------------------------------------------------------
        total_latency_ms = int((time.perf_counter() - start_time) * 1000)
        metadata = UnifiedForecastMetadata(
            evaluation_timestamp=curr_time.isoformat(),
            models_invoked=models_invoked,
            total_latency_ms=total_latency_ms,
            observation_count=len(valid_observations),
            active_cyclone=bool(cyclone_record.is_active if cyclone_record else True),
            satellite_source=provenance.get("satellite", "NONE")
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
            return CenterPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="AnchoredCenterDetection-v1", version="1.0.0", status="UNAVAILABLE"),
                source="FALLBACK_NO_ANCHOR",
                status="MODEL_UNAVAILABLE",
                confidence=0.0,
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
        # Resolve Satellite Imagery Tensor (Real MOSDAC HDF5, Fixture, Custom, or Baseline Zero)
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
            if req.satellite_source in ["REAL_MOSDAC_FILE", "REAL_MOSDAC_INSAT3DS", "OFFLINE_REAL_SATELLITE"] or req.satellite_file_path:
                provenance["satellite"] = "UNAVAILABLE_NO_ANCHOR"
            else:
                provenance["satellite"] = "UNAVAILABLE"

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
                confidence=0.0,
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=c_latency,
                warnings=[msg]
            ), None

        # Prior anchor exists
        prev_lat = float(prior_obs.latitude)
        prev_lon = float(prior_obs.longitude)
        prev_ts = _ensure_utc(prior_obs.timestamp)
        dt_hours = max(0.1, (curr_time - prev_ts).total_seconds() / 3600.0)

        # Check time gap warnings
        center_warnings = []
        if dt_hours > 24.0:
            w = f"Observation gap is large (dt = {dt_hours:.1f}h exceeds 24 hours). Displacements over extended intervals exhibit higher variance."
            warnings.append(w)
            center_warnings.append(w)
        elif dt_hours > 12.0:
            w = f"Observation gap exceeds 12h (dt = {dt_hours:.1f}h)."
            warnings.append(w)
            center_warnings.append(w)

        # -------------------------------------------------------------------------
        # Resolve Satellite Imagery Tensor (Real MOSDAC HDF5, Fixture, Custom, or Baseline Zero)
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
                
                # Strict validation of tensor shape, dtype, finiteness, and range
                if img_tensor.shape != (1, 4, 128, 128):
                    raise ValueError(f"Real satellite tensor shape mismatch: expected (1, 4, 128, 128), got {img_tensor.shape}")
                if img_tensor.dtype != torch.float32:
                    img_tensor = img_tensor.float()
                if not torch.isfinite(img_tensor).all():
                    raise ValueError("Real satellite tensor contains NaN or infinite values.")
                if img_tensor.min() < 0.0 or img_tensor.max() > 1.0:
                    raise ValueError(f"Real satellite tensor values out of bounds [0.0, 1.0]: min={img_tensor.min()}, max={img_tensor.max()}")

                if is_uploaded:
                    provenance["satellite"] = "UPLOADED_MOSDAC_INSAT3DS"
                else:
                    provenance["satellite"] = "REAL_MOSDAC_INSAT3DS"
                
                provenance["pmw"] = "ZERO_FILLED"
                satellite_observation = parse_result.output_contract.model_dump()
                if is_uploaded and satellite_observation:
                    satellite_observation["provenance"] = "UPLOADED_MOSDAC_INSAT3DS"
                    if "metadata" in satellite_observation and isinstance(satellite_observation["metadata"], dict):
                        satellite_observation["metadata"]["provenance"] = "UPLOADED_MOSDAC_INSAT3DS"
                
                # Propagate parser warnings
                for pw in parse_result.warnings:
                    if pw not in warnings:
                        warnings.append(pw)
                    if pw not in center_warnings:
                        center_warnings.append(pw)

            except Exception as e:
                logger.error(f"Failed to process real MOSDAC satellite product: {e}")
                err_msg = f"Real MOSDAC satellite product processing failed: {str(e)}"
                warnings.append(err_msg)
                center_warnings.append(err_msg)
                provenance["satellite"] = "ERROR_UNAVAILABLE"
                provenance["pmw"] = "ZERO_FILLED"
                img_tensor = torch.zeros(1, 4, 128, 128, dtype=torch.float32)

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
                logger.error(f"Synthetic fixture processing failed: {e}")
                warnings.append(f"Synthetic satellite fixture failed: {str(e)}")
                provenance["satellite"] = "ERROR"
                img_tensor = torch.zeros(1, 4, 128, 128, dtype=torch.float32)

        elif req.image is not None:
            img_tensor = torch.tensor(req.image, dtype=torch.float32)
            if img_tensor.dim() == 3:
                img_tensor = img_tensor.unsqueeze(0)
            provenance["satellite"] = "CUSTOM_TENSOR_INPUT"
        else:
            img_tensor = torch.zeros(1, 4, 128, 128, dtype=torch.float32)
            provenance["satellite"] = "UNAVAILABLE"

        try:
            pred_result = ml_service.get_center_detection(
                image_tensor=img_tensor,
                prev_lat=prev_lat,
                prev_lon=prev_lon,
                delta_time_hours=float(dt_hours)
            )
            models_invoked.append("AnchoredCenterDetection-v1")
            c_latency = int((time.perf_counter() - c_start) * 1000)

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
                confidence=0.0,
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=c_latency,
                warnings=center_warnings if center_warnings else None
            ), satellite_observation
        except Exception as e:
            logger.error(f"Error in AnchoredCenterDetector: {e}")
            warnings.append(f"AnchoredCenterDetector failed: {str(e)}")
            return CenterPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="AnchoredCenterDetection-v1", version="1.0.0", status="ACTIVE"),
                source="FALLBACK_NO_ANCHOR",
                status="ERROR",
                confidence=0.0,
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
            wind_knots = float(result.get("maximum_wind", 0.0))
            wind_kmh = round(wind_knots * 1.852, 2)
            category = result.get("category", "Unknown")
            i_latency = int((time.perf_counter() - i_start) * 1000)
            provenance["intensity"] = "MODEL_PREDICTED"

            return IntensityPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="IntensityEstimation-v1", version="1.0.0", status="ACTIVE"),
                maximum_sustained_wind_kmh=wind_kmh,
                central_pressure_hpa=None,
                classification=category,
                confidence=0.0,
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=i_latency
            )
        except Exception as e:
            logger.error(f"Error in IntensityEstimator: {e}")
            warnings.append(f"IntensityEstimator failed: {str(e)}")
            provenance["intensity"] = "ERROR"
            return None

    def _run_ri_prediction(
        self,
        req: UnifiedForecastRequest,
        curr_lat: Optional[float],
        curr_lon: Optional[float],
        curr_wind_knots: float,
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

        ri_start = time.perf_counter()
        lat_n = curr_lat / 30.0
        lon_n = (curr_lon - 40.0) / 60.0
        wind_n = curr_wind_knots / 150.0
        month_n = curr_time.month / 12.0

        input_tensor = torch.tensor([[lat_n, lon_n, wind_n, month_n]], dtype=torch.float32)

        try:
            result = ml_service.get_rapid_intensification(input_tensor)
            models_invoked.append("RIPrediction-v1")
            prob = round(float(result.get("ri_probability", 0.0)), 4)
            is_ri = result.get("is_ri_expected", prob > 0.5)
            classification = "Rapid Intensification Expected" if is_ri else "No Rapid Intensification"
            ri_latency = int((time.perf_counter() - ri_start) * 1000)
            provenance["rapid_intensification"] = "MODEL_PREDICTED"

            return RIPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="RIPrediction-v1", version="1.0.0", status="ACTIVE"),
                risk_probability=prob,
                classification=classification,
                confidence=0.0,
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=ri_latency
            )
        except Exception as e:
            logger.error(f"Error in RIPredictor: {e}")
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

        # Track model strictly expects exactly 8 historical observations (24h history)
        if len(up_to_current_observations) < 8:
            w = f"Track forecasting requires 8 historical sequential 3-hourly observations. Found {len(up_to_current_observations)} verified observations."
            warnings.append(w)
            provenance["track_forecast"] = "INSUFFICIENT_OBSERVATIONS"
            return None

        t_start = time.perf_counter()
        seq_obs = up_to_current_observations[-8:]

        seq_data = []
        for obs in seq_obs:
            lat_n = obs.latitude / 30.0
            lon_n = (obs.longitude - 40.0) / 60.0
            w_knots = obs.maximum_wind / 1.852 if obs.maximum_wind and obs.maximum_wind > 100 else (obs.maximum_wind if obs.maximum_wind else 45.0)
            wind_n = w_knots / 150.0
            p_val = obs.central_pressure if obs.central_pressure else 995.0
            pres_n = (p_val - 900.0) / 150.0
            seq_data.append([lat_n, lon_n, wind_n, pres_n])

        input_tensor = torch.tensor([seq_data], dtype=torch.float32)

        try:
            result = ml_service.get_track_prediction(input_tensor)
            models_invoked.append("TrackForecasting-v1")
            raw_track = result.get("forecast_track", [])

            forecast_points = []
            for item in raw_track:
                pred_lat = round(float(item["latitude"]) * 30.0, 4)
                pred_lon = round((float(item["longitude"]) * 60.0) + 40.0, 4)
                # Circular wrapping
                while pred_lon > 180.0:
                    pred_lon -= 360.0
                while pred_lon < -180.0:
                    pred_lon += 360.0
                pred_lat = max(-90.0, min(90.0, pred_lat))

                forecast_points.append(
                    TrackForecastPoint(
                        lead_hours=int(item["forecast_hour"]),
                        latitude=pred_lat,
                        longitude=pred_lon,
                        confidence=0.0
                    )
                )

            t_latency = int((time.perf_counter() - t_start) * 1000)
            provenance["track_forecast"] = "MODEL_PREDICTED"

            return TrackPredictionResponse(
                cyclone_id=req.cyclone_id,
                model=ModelStatus(name="TrackForecasting-v1", version="1.0.0", status="ACTIVE"),
                forecast=forecast_points,
                generated_at=datetime.now(timezone.utc).isoformat(),
                latency_ms=t_latency
            )
        except Exception as e:
            logger.error(f"Error in TrackPredictor: {e}")
            warnings.append(f"TrackPredictor failed: {str(e)}")
            provenance["track_forecast"] = "ERROR"
            return None

orchestrator_service = CycloneIntelligenceOrchestrator()