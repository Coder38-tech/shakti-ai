import json
from typing import Dict, Any
from app.ai.state import AgentState
from app.ai.gpt_service import gpt_service
from app.ml.service import ml_service
from app.qdrant.client import qdrant_service
from app.repositories.cyclone import cyclone as cyclone_repo
from app.core.database import AsyncSessionLocal
from app.core.exceptions import ModelNotTrainedException
from app.models.registry import ModelRegistryModel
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
    """Fetches comprehensive cyclone data from PostgreSQL database including observations."""
    try:
        async with AsyncSessionLocal() as db:
            # Fetch all active cyclones with their observations
            active_cyclones = await cyclone_repo.get_active_cyclones(db)
            
            if active_cyclones:
                cyclones_data = []
                for c in active_cyclones:
                    # Load observations for each cyclone
                    full_cyclone = await cyclone_repo.get_with_observations(db, id=c.id)
                    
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
                    
                    # Add observation data
                    if full_cyclone and full_cyclone.observations:
                        latest_obs = sorted(full_cyclone.observations, key=lambda o: o.timestamp, reverse=True)[0]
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
                        cyclone_info["total_observations"] = len(full_cyclone.observations)
                    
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
            except Exception:
                pass
                
    except Exception as e:
        state["errors"].append(f"Database Fetch Failed: {str(e)}")
    return state

async def ml_prediction_node(state: AgentState) -> AgentState:
    """Runs verified PyTorch ML models if requested."""
    if state.get("errors") or state.get("detected_intent") != "ml_prediction": return state
    
    try:
        track = ml_service.get_track_prediction(input_data=None) 
        state["ml_outputs"] = {"track": track}
    except ModelNotTrainedException as e:
        state["ml_outputs"] = {"status": "Models are loaded but require production training data for accurate predictions."}
    except Exception as e:
        state["ml_outputs"] = {"status": f"ML models available but encountered: {str(e)[:100]}"}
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
