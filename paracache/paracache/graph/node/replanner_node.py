import json
import uuid
from typing import Any, Dict, List

from langchain.tools import Tool
from langchain_core.messages import (AIMessage, HumanMessage, SystemMessage,
                                     ToolCall, ToolMessage)
from langchain_core.tools import Tool

from paracache.agent import AgentManager
from paracache.core.logging import get_logger
from paracache.graph.state import SystemState
from paracache.tool_system.tool_warehouse import load_tools

replanner = AgentManager('replanner')

logger = get_logger(__name__)

def convert_tool_description_for_replanner(tools: List[Tool], tools_descriptions: Dict[str, Dict[str, str]] = None) -> List[str]:  
    """
    Convert LangChain tools to Planner-readable tool descriptions

    Args:
        tools (List[StructuredTool]): LangChain tool list
        tools_justifications (Dict[str, Dict[str, str]]): Tool reasons and descriptions, dictionary with tool names as keys and reasons and descriptions as values

    Returns:
        List[str]: Formatted tool description list
    """
    formatted_descriptions = []  

    for index, tool in enumerate(tools, 1):  
        # Get tool name
        tool_name = tool.name

        # Get tool description
        tool_description = getattr(tool, "description", "")

        # Get corresponding tool reason
        # description_info = tools_descriptions.get(tool_name, {})  
        # tool_justification = justification_info.get("justification", "No justification available.")  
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


def create_full_conversation(state: SystemState) -> List[Any]:  
    """
    Create complete conversation record based on given state information, including tool descriptions, user input and history.

    Args:
        state (Dict[str, Any]): State dictionary containing available tools, tool reasons, tasks, replanning thoughts and enhanced user input.

    Returns:
        List[Any]: Complete conversation record, including user input, task history, and current file status.
    """
    conversation = []  

    # Organize enhanced user input
    user_query = state.get("user_query", "")  
    upload_files = state.get("upload_files", [])  
    
    user_input_info = f"The user query is: {user_query} "  
    
    if upload_files:  
        file_list = ', '.join(upload_files)  # Convert file list to string
        user_input_info += f" Uploaded files: {file_list}."  # Add file information

    
    conversation.append(HumanMessage(content=user_input_info))  

    # Process tasks and replanning thoughts to create history
    tasks = state['tasks']  
    replan_thoughts = state.get("replan_thoughts", [])  

    for task in tasks:  

        # Create tool call request message
        tool_call = ToolCall(  
            id=f"call_{uuid.uuid4().hex[:8]}",  
            name=task["tool_name"],  
            args=task["input_params"]  
        )  
        ai_message = AIMessage(  
            content=task["thought"],  
            tool_calls=[tool_call]  
        )  
        conversation.append(ai_message)  

        # Create tool call response message
        if "response" in task:  
            tool_message = ToolMessage(  
                content=json.dumps(task["response"]),  
                name=task["tool_name"],  
                tool_call_id=tool_call['id'] 
            )  
        else:  
            error_response = {  
                "status": "fail",  
                "message": "Tool failed to execute. Since the last plan, there was an error executing the previous tasks."  
            }  
            tool_message = ToolMessage(  
                content=json.dumps(error_response),  
                name=task["tool_name"],  
                tool_call_id=tool_call['id']  
            )  
        
        conversation.append(tool_message)  

        task_id = task["id"]  

        # Check and add replanning thought information
        if task_id in (thought["plan_after_task_id"] for thought in replan_thoughts):  
            for thought_data in replan_thoughts:  
                if thought_data["plan_after_task_id"] == task_id:  
                    # ai_thought = SystemMessage(content=thought_data["thought"])  
                    # conversation.append(ai_thought)  
                    feedback_message = AIMessage(content=thought_data["action"])  
                    conversation.append(feedback_message)  


    # Get session_files list from state
    session_files = state.get('session_files', [])  

    if session_files:  
        file_list_str = ", ".join(session_files)  
        file_message = SystemMessage(content=f"The currently existed files are: {file_list_str}.")  
        conversation.append(file_message)

    return conversation  


def replanner_node(state: SystemState):  
    """ Process historical messages, replan
    """
    # Get enhanced user input and session files from state
    # enhanced_user_input = state.get("enhanced_user_input", [])  
    # session_files = state.get("session_files", [])  
    
    # Get available tools and their reasons
    available_tools = state.get("available_tools", []) 
    available_tools = load_tools(tool_names=available_tools)
    
     
    # tools_descriptions = state.get("tools_descriptions", [])  
    
    # Convert tools and reasons to description format
    # tool_descriptions = convert_tool_description_for_replanner(tools=available_tools, tools_descriptions=tools_descriptions)  
    tool_descriptions = convert_tool_description_for_replanner(tools=available_tools)  
    
    # Calculate number of available tools
    num_tools = len(tool_descriptions)

    # Record parameter information about to call planner
    logger.info("Invoking planner with the following parameters:")  
    logger.info(f"Number of tools: {num_tools}")  
    logger.info(f"Tool descriptions: {tool_descriptions}")  
    
    full_history = create_full_conversation(state = state)
    
    
    # Generate the plan using the planner
    new_plan = replanner.invoke(
        {
            "tool_descriptions": "\n".join(tool_descriptions),
            "num_tools": num_tools,
            "new_task_id": len(state['tasks']) + 1,
            "history_placeholder" : full_history,
        }
    )

    # Convert Task objects to dictionaries  
    new_tasks_dicts = []  
    for task in new_plan.tasks:  
        task_dict = task.model_dump()
        new_tasks_dicts.append(task_dict)  
    
    logger.info(new_tasks_dicts)

    updated_tasks = state['tasks'].copy()
    updated_tasks.extend(new_tasks_dicts)


    # Return a dictionary containing tasks
    return {"tasks": updated_tasks}  