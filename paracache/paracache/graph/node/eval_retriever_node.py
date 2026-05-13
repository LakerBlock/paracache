from paracache.core.logging import get_logger
from paracache.graph.state import SystemState
from paracache.tool_system.tool_warehouse import load_tools

from ..config import RETRIEVER_TOOLS_TOP_K



logger = get_logger(__name__)

def eval_retriever_node(state: SystemState):  
    """Process user input and manage tool lookup and reason storage.

    This method is responsible for interacting with backend APIs to get enhanced user input and find suitable tools based on user queries.
    Subsequently saves tool names and their reasons for later use.

    Args:
        state (Dict[str, Any]): Contains user query and other state information, example:
            {  
                "user_query": "What tools are available?"  
            }  

    Returns:  
        Dict[str, Any]: Updated state information including enhanced user input, available tools and reason dictionary.
        Example:
            {  
                "enhanced_user_input": "Enhanced query...",  
                "available_tools": ["tool1", "tool2"],  
                "tools_justifications": {  
                    "tool1": "Justification for tool1",  
                    "tool2": "Justification for tool2"  
                }  
            }  
            
    Example:  
        >>> state = {  
        >>>     "user_query": "What tools are available?"  
        >>> }  
        >>> result = retriever(state)  
        >>> print(result)  
    """  
    
    # Perform topk tool query for each tool, finally
    target_tool_names = state.get("target_tool_names", [])
    
    # tool_descriptions_from_db = tool_description_search(tool_names=target_tool_names)
    
    # Assume `reranked_tools` contains the result from the reranking model  
    # tools_descriptions = {}  # Used to save tool names and their detailed descriptions

    # for tool_info in tool_descriptions_from_db:  
        
    #     tool_description = tool_info['description'] 

    #     tool_name = tool_info['metadata']['tool_name']
    #     # Store tool name, reason and description in dictionary
    #     tools_descriptions[tool_name] = {  
    #         'description': tool_description  
    #     }    

    try :
        tools =  load_tools(target_tool_names)  
    
    except Exception:  
        raise ValueError("No tools were loaded. Please ensure that the specified tool names are valid.")  
    
    
    # Update state information
    state_update = {    
        "available_tools": target_tool_names,  
        # 'tools_descriptions': tools_descriptions,
    }  

    return state_update  