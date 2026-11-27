from langgraph.graph import StateGraph, END
from app.ai.state import AgentState
from app.ai.nodes import (
    intent_node, cyclone_data_node, ml_prediction_node,
    retrieval_node, reasoning_node, advisory_node
)

def create_ai_workflow():
    workflow = StateGraph(AgentState)
    
    workflow.add_node("intent", intent_node)
    workflow.add_node("cyclone_data", cyclone_data_node)
    workflow.add_node("ml", ml_prediction_node)
    workflow.add_node("retrieval", retrieval_node)
    workflow.add_node("reasoning", reasoning_node)
    workflow.add_node("advisory", advisory_node)
    
    workflow.add_edge("intent", "cyclone_data")
    workflow.add_edge("cyclone_data", "ml")
    workflow.add_edge("ml", "retrieval")
    workflow.add_edge("retrieval", "reasoning")
    workflow.add_edge("reasoning", "advisory")
    workflow.add_edge("advisory", END)
    
    workflow.set_entry_point("intent")
    
    return workflow.compile()

ai_workflow = create_ai_workflow()
