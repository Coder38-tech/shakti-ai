from datetime import timezone
import json
import math
from typing import Dict, Any
import torch
from app.ai.state import AgentState
from app.ai.gpt_service import gpt_service
from app.ml.service import ml_service
from app.qdrant.client import qdrant_service
from app.repositories.cyclone import cyclone as cyclone_repo, _ensure_utc
from app.core.database import AsyncSessionLocal
from app.core.exceptions import ModelNotTrainedException
from app.core.logging import logger
from app.models.registry import ModelRegistryModel
from app.services.orchestrator_service import _wind_to_knots
from sqlalchemy import select

async def intent_node(state: AgentState) -> AgentState:
    """Classifies user intent (e.g. status_query, advisory, ml_prediction)."""
    if state.get("errors"): return state
    
    prompt = """You are an intent classifier for a tropical cyclone monitoring system called SHAKTI AI.
Classify the user's message into ONE of these categories:
- status_query: Asking about current cyclone status, position, intensity, or conditions
- advisory: Requesting an official advisory, warning, or safety bulletin
- ml_prediction: Asking about forecasts, predictions, track or intensity outlook
- historical: Asking about past cyclones or historical data
- system: Asking about system status, models, or technical details
- general: General greeting, off-topic, or unclear intent

Respond with ONLY the category name, nothing else."""
    try:
        intent = await gpt_service.generate_completion(prompt, state["user_input"])
        state["detected_intent"] = intent.strip().lower().replace(".", "")
    except Exception as e:
        state["errors"].append(f"Intent Detection Failed: {str(e)}")
        state["detected_intent"] = "general"
    return state

async def cyclone_data_node(state: AgentState) -> AgentState:
    """Fetches comprehensive cyclone data from database including latest observations."""
    try:
        async with AsyncSessionLocal() as db:
            # Fetch all active cyclones with their latest observation & count (no N+1 queries)
            active_summaries = await cyclone_repo.get_active_cyclones_with_observation_summary(db)

            if active_summaries:
                cyclones_data = []
                for c, latest_obs, total_obs in active_summaries:
                    cyclone_info = {
                        "id": c.id,
                        "name": c.name,
                        "basin": c.basin,
                        "season": c.season,
                        "source": c.source,
                        "category": c.current_category,
                        "is_active": c.is_active,
                        "status": c.status,
                        "start_time": c.start_time.isoformat() if c.start_time else None,
                    }

                    if latest_obs is not None:
                        cyclone_info["latest_observation"] = {
                            "timestamp": latest_obs.timestamp.isoformat() if latest_obs.timestamp else None,
                            "latitude": latest_obs.latitude,
                            "longitude": latest_obs.longitude,
                            "maximum_wind_kmh": latest_obs.maximum_wind,
                            "central_pressure_hpa": latest_obs.central_pressure,
                            "movement_direction_deg": latest_obs.movement_direction,
                            "movement_speed_kmh": latest_obs.movement_speed,
                            "data_source": latest_obs.source,
                        }
                        cyclone_info["total_observations"] = total_obs

                    cyclones_data.append(cyclone_info)

                state["cyclone_data"] = {
                    "active_cyclone_count": len(cyclones_data),
                    "cyclones": cyclones_data,
                }
            else:
                state["cyclone_data"] = {
                    "active_cyclone_count": 0,
                    "cyclones": [],
                    "message": "No active tropical cyclones in the monitored Indian Ocean region."
                }

            # Also fetch ML model status
            try:
                result = await db.execute(select(ModelRegistryModel))
                db_models = result.scalars().all()
                state["cyclone_data"]["ml_models"] = [
                    {"name": m.model_name, "status": m.status, "task": m.task}
                    for m in db_models
                ]
            except Exception as model_err:
                logger.warning("Failed to fetch ML model registry status in AI node: %s", model_err)

    except Exception as e:
        logger.exception("Database fetch failed in cyclone_data_node: %s", e)
        state["errors"].append(f"Database Fetch Failed: {str(e)}")
    return state

async def ml_prediction_node(state: AgentState) -> AgentState:
    """Runs verified PyTorch ML models only when valid database inputs exist, reporting explicit component statuses."""
    if state.get("errors") or state.get("detected_intent") != "ml_prediction":
        return state

    cyclone_data = state.get("cyclone_data") or {}
    cyclones = cyclone_data.get("cyclones") or []
    if not cyclones:
        state["ml_outputs"] = {
            "track": {"status": "UNAVAILABLE", "reason": "No active cyclone in database."},
            "center": {"status": "SATELLITE_UNAVAILABLE", "reason": "No active cyclone or satellite imagery."},
            "intensity": {"status": "UNAVAILABLE", "reason": "No active cyclone in database."},
            "rapid_intensification": {"status": "UNAVAILABLE", "reason": "No active cyclone in database."},
        }
        return state

    primary = cyclones[0]
    cyclone_id = primary["id"]
    outputs: Dict[str, Any] = {
        "cyclone_id": cyclone_id,
        "center": {
            "status": "SATELLITE_UNAVAILABLE",
            "reason": "Satellite imagery not provided to chat workflow; CNN center detection skipped.",
        },
    }

    try:
        async with AsyncSessionLocal() as db:
            cyclone_record = await cyclone_repo.get_with_observations(db, cyclone_id)
        raw_obs = cyclone_record.observations if (cyclone_record and cyclone_record.observations) else []
        valid_obs = [
            o for o in raw_obs
            if o.latitude is not None
            and o.longitude is not None
            and math.isfinite(o.latitude)
            and math.isfinite(o.longitude)
            and -90.0 <= o.latitude <= 90.0
            and -180.0 <= o.longitude <= 180.0
        ]
        valid_obs.sort(key=lambda o: _ensure_utc(o.timestamp))

        if not valid_obs:
            outputs["intensity"] = {"status": "UNAVAILABLE", "reason": "No valid observations available."}
            outputs["rapid_intensification"] = {"status": "UNAVAILABLE", "reason": "No valid observations available."}
            outputs["track"] = {"status": "UNAVAILABLE", "reason": "Insufficient observations (0 < 8)."}
            state["ml_outputs"] = outputs
            return state

        latest = valid_obs[-1]
        latest_ts = _ensure_utc(latest.timestamp)

        # Intensity
        if ml_service.intensity_estimator.is_loaded:
            int_tensor = torch.tensor(
                [[latest.latitude / 30.0, (latest.longitude - 40.0) / 60.0, (latest_ts.year - 1990.0) / 33.0, latest_ts.month / 12.0]],
                dtype=torch.float32,
            )
            int_res = ml_service.get_intensity_estimation(int_tensor)
            outputs["intensity"] = {"status": "PREDICTED", **int_res}
        else:
            outputs["intensity"] = {"status": "UNAVAILABLE", "reason": "Intensity model not loaded."}

        # Rapid Intensification
        wind_knots = _wind_to_knots(latest.maximum_wind, latest.source)
        if not ml_service.ri_predictor.is_loaded:
            outputs["rapid_intensification"] = {"status": "UNAVAILABLE", "reason": "RI model not loaded."}
        elif wind_knots is None:
            outputs["rapid_intensification"] = {"status": "UNAVAILABLE", "reason": "Missing observed wind speed."}
        else:
            ri_tensor = torch.tensor(
                [[latest.latitude / 30.0, (latest.longitude - 40.0) / 60.0, wind_knots / 150.0, latest_ts.month / 12.0]],
                dtype=torch.float32,
            )
            ri_res = ml_service.get_rapid_intensification(ri_tensor)
            outputs["rapid_intensification"] = {"status": "PREDICTED", **ri_res}

        # Track Forecast (requires 8 sequential 3-hourly observations)
        if not ml_service.track_predictor.is_loaded:
            outputs["track"] = {"status": "UNAVAILABLE", "reason": "Track model not loaded."}
        elif len(valid_obs) < 8:
            outputs["track"] = {
                "status": "INSUFFICIENT_OBSERVATIONS",
                "reason": f"Track forecasting requires 8 sequential 3-hourly observations; found {len(valid_obs)}.",
            }
        else:
            seq = valid_obs[-8:]
            ts_list = [_ensure_utc(o.timestamp) for o in seq]
            gaps = [(ts_list[i] - ts_list[i - 1]).total_seconds() / 3600.0 for i in range(1, len(ts_list))]
            if any(g <= 0.0 or abs(g - 3.0) > 1.0 for g in gaps):
                outputs["track"] = {
                    "status": "IRREGULAR_OBSERVATION_INTERVALS",
                    "reason": "Observation intervals do not match 3-hourly cadence.",
                }
            else:
                seq_rows = []
                valid_seq = True
                for o in seq:
                    wk = _wind_to_knots(o.maximum_wind, o.source)
                    if wk is None:
                        valid_seq = False
                        break
                    pres = float(o.central_pressure) if o.central_pressure is not None else 1000.0
                    seq_rows.append([o.latitude / 30.0, (o.longitude - 40.0) / 60.0, wk / 150.0, (pres - 900.0) / 150.0])
                if not valid_seq:
                    outputs["track"] = {"status": "MISSING_WIND_SPEED", "reason": "Missing wind speed in sequence."}
                else:
                    trk_res = ml_service.get_track_prediction(torch.tensor([seq_rows], dtype=torch.float32))
                    outputs["track"] = {"status": "PREDICTED", **trk_res}

    except ModelNotTrainedException as e:
        outputs["track"] = {"status": "UNAVAILABLE", "reason": str(e)}
    except Exception as e:
        logger.exception("ML prediction node failed: %s", e)
        outputs["error"] = f"ML execution error: {str(e)}"

    state["ml_outputs"] = outputs
    return state

async def retrieval_node(state: AgentState) -> AgentState:
    """Fetches official documents from Qdrant (if available)."""
    # Skip Qdrant retrieval errors silently — it's supplementary
    try:
        if qdrant_service and qdrant_service.client:
            results = await qdrant_service.search("official_cyclone_knowledge", query_vector=[0.0]*384)
            state["retrieved_context"] = [r["payload"].get("text", "") for r in results] if results else []
    except Exception:
        state["retrieved_context"] = []
    return state

async def reasoning_node(state: AgentState) -> AgentState:
    """Uses Gemini to reason over VERIFIED data. Produces comprehensive cyclone intelligence."""
    if state.get("errors"): return state
    
    cyclone_data = state.get('cyclone_data', {})
    ml_outputs = state.get('ml_outputs', {})
    intent = state.get('detected_intent', 'general')
    
    system_prompt = f"""You are SHAKTI AI AI, an expert tropical cyclone intelligence assistant developed for India's disaster management authorities.
You are powered by deep learning models and real-time data from IMD (India Meteorological Department), NOAA IBTrACS, and ISRO MOSDAC satellite systems.

YOUR VERIFIED DATA FROM DATABASE:
{json.dumps(cyclone_data, indent=2, default=str)}

ML MODEL OUTPUTS:
{json.dumps(ml_outputs, indent=2, default=str)}

USER INTENT: {intent}

CRITICAL RULES:
1. ONLY use the verified data provided above. NEVER fabricate coordinates, wind speeds, pressure, or timestamps.
2. Present data in a clear, structured format suitable for disaster management decision-makers.
3. Include the cyclone name, ID, basin, category, position (lat/lon), wind speed, pressure, and movement if available.
4. When discussing categories, use the IMD scale: Depression → Deep Depression → Cyclonic Storm → Severe Cyclonic Storm → Very Severe Cyclonic Storm → Extremely Severe Cyclonic Storm → Super Cyclonic Storm.
5. If no active cyclones exist, clearly state so and provide general safety information.
6. For wind speeds, note whether values are in km/h or knots.
7. Be concise but comprehensive. Use bullet points for key parameters.
8. If asked about predictions/forecasts, report ML model status honestly.
9. Always mention the data source and timestamp for accountability.
10. End with a brief risk assessment or recommendation when discussing active cyclones."""

    try:
        reasoning = await gpt_service.generate_completion(system_prompt, state["user_input"])
        state["reasoning_trace"] = reasoning
    except Exception as e:
        state["errors"].append(f"AI Reasoning Failed: {str(e)}")
    return state

async def advisory_node(state: AgentState) -> AgentState:
    """Drafts final advisory."""
    if state.get("errors"): 
        # Even with errors, try to provide a useful response
        error_msg = ', '.join(state['errors'])
        state["final_response"] = f"System Error: {error_msg}"
        return state
        
    state["final_response"] = state.get("reasoning_trace", "No analysis could be generated at this time.")
    return state
