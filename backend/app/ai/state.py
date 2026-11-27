from typing import TypedDict, List, Dict, Any, Optional

class AgentState(TypedDict):
    """
    Represents the state of the LangGraph AI agent workflow.
    Numerical values and reasoning are strictly segregated to prevent hallucination.
    """
    # Inputs
    user_input: str
    image_bytes: Optional[bytes]
    audio_bytes: Optional[bytes]
    
    # Processed Data
    detected_intent: Optional[str]
    cyclone_data: Optional[Dict[str, Any]] # Verified DB records
    ml_outputs: Optional[Dict[str, Any]] # Verified PyTorch outputs
    retrieved_context: Optional[List[str]] # Verified Qdrant official docs
    
    # Generated
    reasoning_trace: Optional[str]
    advisory_draft: Optional[str]
    translated_response: Optional[str]
    
    # Status
    errors: List[str]
    final_response: Optional[str]
