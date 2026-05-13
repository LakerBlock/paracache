from paracache.core.logging import get_logger
from paracache.graph.state import SystemState

logger = get_logger(__name__)

def should_replan(state: SystemState):
    
    if state.get('replan_thoughts'): 
        
        return "replanner_node"
    
    else: 
        return "planner_node"