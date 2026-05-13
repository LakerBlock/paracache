from paracache.core.logging import get_logger
from paracache.graph.state import SystemState
from langgraph.types import Command 

logger = get_logger(__name__)

def should_continue(state: SystemState):  
    analyst_output = state['analyst_output']  
    
    if 'message' in analyst_output:  
        msg_details = analyst_output['message']  
        
        if 'action' in msg_details:  
            updated_thoughts = state.get('replan_thoughts', []).copy()  
            updated_thoughts.append({  
                "plan_after_task_id": len(state['tasks']),  
                "thought": analyst_output.get('thought', ''),  
                "action": msg_details["action"]  
            })  
            
            # Use goto instead of next
            return Command(  
                goto="replanner_node" if not msg_details['need_new_tool'] else "retriever_node",  
                update={"replan_thoughts": updated_thoughts}  
            )  
        
        elif 'response' in msg_details:  
            return "output_node"  
        
        else:  
            logger.error("No valid action or response present in the message.")  
    
    else:  
        logger.error("Message key not found.")  
        return "error_node"  