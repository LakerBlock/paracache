import json
from paracache.core.logging import get_logger
from paracache.graph.state import SystemState
from paracache.tool_system.tool_warehouse import (enhance_user_input,
                                                  load_tools, rerank_tools,
                                                  semantic_tool_search)

from ..config import RETRIEVER_TOOLS_TOP_K


logger = get_logger(__name__)

def retriever_node(state: SystemState):  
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
。  

    Example:  
        >>> state = {  
        >>>     "user_query": "What tools are available?"  
        >>> }  
        >>> result = retriever(state)  
        >>> print(result)  
    """  
    if state.get('replan_thoughts'):  
        action = state['replan_thoughts'][-1]['action']  
        query = enhance_user_input(action)
    else:  
        user_input = state.get("user_query", "")
        session_files = state.get("session_files", [])   
        if session_files:  # Check if session_files is not empty
            files_description = f" Input files include: {', '.join(session_files)}。"  # Generate file description string
            user_input += files_description  # Add file description to user input
        query = enhance_user_input(user_input)          

        # query = state['enhanced_user_input']
    
    # Perform topk tool query for each tool, finally
    candidate_tools = []
    for tool in query["ideal_tools"]:
        tool_description = f"The ideal tool description is : {tool['name']} — {tool['functionality']} Used for {tool['operation']}"
        candidate_tools.extend(semantic_tool_search(query=tool_description,top_k=RETRIEVER_TOOLS_TOP_K))    
    
    # Remove duplicate tools
    unique_candidate_tools = list({json.dumps(tool, sort_keys=True): tool for tool in candidate_tools}.values())
    # Search and reorder tools
    # candidate_tools = semantic_tool_search(query=query,top_k=RETRIEVER_TOOLS_TOP_K)  
    reranked_tools = rerank_tools(user_input=query, tool_descriptions=candidate_tools)  

    # Assume `reranked_tools` contains the result from the reranking model  
    tools_descriptions = {}  # Used to save tool names and their detailed descriptions
    tool_names = []  # Used to load tool names

    for tool_info in reranked_tools:  
        
        tool_name = tool_info['name']  
        # tool_justification = tool_info['justification']  
        tool_description = tool_info['description'] 

        # Store tool name, reason and description in dictionary
        tools_descriptions[tool_name] = {  
            # 'justification': tool_justification,  
            'description': tool_description  
        }  
        tool_names.append(tool_name)  # Only save names for loading tools

    # tools = load_tools(tool_names) 
    tools = tool_names
     

    if not tools:  
        raise ValueError("No tools were loaded. Please ensure that the specified tool names are valid.")  
    
    # Update state information
    state_update = {    
        "available_tools": tools,  
        'tools_descriptions': tools_descriptions,
    }  

    return state_update  