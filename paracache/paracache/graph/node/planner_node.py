import os
from typing import Dict, List

from langchain.tools import Tool

from paracache.agent import AgentManager
from paracache.core.logging import get_logger
from paracache.graph.state import SystemState
from paracache.tool_system.tool_warehouse import load_tools

planner = AgentManager('planner')

logger = get_logger(__name__)

def convert_tool_description_for_planner(tools: List[Tool], tools_descriptions: Dict[str, Dict[str, str]] = None) -> List[str]:  
    """
    Convert LangChain tools to Planner-readable tool descriptions

    Args:
        tools (List[StructuredTool]): LangChain tool list
        tools_justifications (Dict[str, Dict[str, str]]): Tool reasons and descriptions, dictionary with tool names as keys and descriptions as values

    Returns:
        List[str]: Formatted tool description list
    """
    formatted_descriptions = []  

    for index, tool in enumerate(tools, 1):  
        # Get tool name
        tool_name = tool.name

        # Get tool description - this is shorter, uses fewer tokens
        tool_description = getattr(tool, "description", "")

        # Get corresponding tool reason
        # description_info = tools_descriptions.get(tool_name, {})  
        # tool_description = description_info.get("description", "No description available.")  

        # Format basic information
        formatted_desc = (  
            f"{index}. Tool name: \"{tool_name}\"\n"  
            f"   Tool Description: {tool_description}\n"  
            # f"   Justification: {tool_justification}\n"  
        )  
        
        # Process parameter information
        if hasattr(tool, "args_schema"):  
            schema_dict = tool.args_schema.model_json_schema() if tool.args_schema else {}  
            
            formatted_desc += "   Parameters Info:\n"  
            
            properties = schema_dict.get("properties", {})  
            required_params = schema_dict.get("required", [])  
            
            for param_name, param_info in properties.items():  
                param_desc = param_info.get("description", "")  
                param_type = param_info.get("type", "")  
                param_default = param_info.get("default", None)  
                # Mark required parameters
                required_mark = "(Required)" if param_name in required_params else ""
                # Add default value information (if any)
                default_info = f" Default: {param_default}." if param_default is not None else ""
                # Format parameter information
                param_text = (  
                    f"     - {param_name}{required_mark}: {param_desc}. Type: {param_type}{default_info}\n"  
                )  
                formatted_desc += param_text  

        formatted_descriptions.append(formatted_desc)  
    
    return formatted_descriptions  

def planner_node(state: SystemState):  
    """Node for processing user input and planning tool execution.

    This method is responsible for getting user input and session files from system state, and generating corresponding tool descriptions. Then, it calls the planner to execute corresponding tasks and converts results to dictionary list as output.

    Args:
        state (SystemState): Object containing all system state information, including user input, available tools, etc.

    Returns:
        dict: A dictionary containing a list of execution task steps.
              Example: {"tasks": [{"id": 1, "tool_name": "merge_pdfs", ...}, ...]}

    Raises:
        PlannerException: This exception is thrown if an error occurs when calling planning tools.

    Example:  
        >>> state = SystemState(...)  
        >>> result = planner_node(state)  
        >>> print(result)  
        {"tasks": [...]}  
    """  
    # Get enhanced user input and session files from state
    user_query = state.get("user_query", [])  
    upload_files = state.get("upload_files", [])  
    
    # Get available tools and their reasons
    available_tools = state.get("available_tools", []) 
    available_tools = load_tools(tool_names=available_tools)
    # print(available_tools)
    # tools_descriptions = state.get("tools_descriptions", [])  
    
    # Convert tools and reasons to description format
    # tool_descriptions = convert_tool_description_for_planner(tools=available_tools, tools_descriptions=tools_descriptions)  
    tool_descriptions = convert_tool_description_for_planner(tools=available_tools)  
    
    # Calculate number of available tools (plus one because there's a default task)
    num_tools = len(tool_descriptions)
    
    # Create user input information string, including enhanced user input
    user_input_info = f"The user query is: {user_query} "  

    # Check if there are uploaded session files and add file list to user input information
    if upload_files:
        # Extract filename and extension for each file
        file_names = [os.path.basename(file) for file in upload_files]
        file_list = ', '.join(file_names)  # Convert filename list to string
        user_input_info += f" Uploaded files: {file_list}."  # Add file information

    # Record parameter information about to call planner
    logger.info("Invoking planner with the following parameters:")  
    logger.info(f"Number of tools: {num_tools}")  
    logger.info(f"Tool descriptions: {tool_descriptions}")  
    logger.info(f"User input information: {user_input_info}")  
    
    # Call planner's invoke method to execute tasks
    plan = planner.invoke({  
        "num_tools": num_tools,  
        "tool_descriptions": tool_descriptions,  
        "user_input_info": user_input_info,  
    })  
    
    # Convert Task objects to dictionary format and store in tasks_dicts list
    tasks_dicts = []
    for task in plan.tasks:
        task_dict = task.model_dump()  # Use model_dump method to convert task to dictionary
        tasks_dicts.append(task_dict)  # Add converted task dictionary to list

    # Record generated task dictionary information
    logger.info(tasks_dicts)

    # Return a dictionary containing tasks
    return {"tasks": tasks_dicts}  