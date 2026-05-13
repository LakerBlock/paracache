from typing import Dict
from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolCall,
    ToolMessage,
)
import json
import uuid

def create_paracache_conversation(state: Dict):
    
    conversation = []
    
    user_query = state.get("user_query", "")
    upload_files = state.get("upload_files", [])
    
    user_input_info = f"The user query is: {user_query} "

    if upload_files:
        file_list = ", ".join(upload_files)  # Convert file list to string
        user_input_info += f" Uploaded files: {file_list}."  # Add file information

    conversation.append(HumanMessage(content=user_input_info))
    
    tasks = state["tasks"]
    replan_thoughts = state.get("replan_thoughts", [])

    for task in tasks:

        # Create tool call request message
        tool_call = ToolCall(
            id=f"call_{uuid.uuid4().hex[:8]}",
            name=task["tool_name"],
            args=task["input_params"],
        )
        ai_message = AIMessage(content=task["thought"], tool_calls=[tool_call])
        conversation.append(ai_message)

        # Create tool call response message
        if "response" in task:
            tool_message = ToolMessage(
                content=json.dumps(task["response"]),
                name=task["tool_name"],
                tool_call_id=tool_call["id"],
            )
        else:
            error_response = {
                "status": "fail",
                "message": "Tool failed to execute. Since the last plan, there was an error executing the previous tasks.",
            }
            tool_message = ToolMessage(
                content=json.dumps(error_response),
                name=task["tool_name"],
                tool_call_id=tool_call["id"],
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

    final_response = state.get("final_response", "")
    
    conversation.append(AIMessage(content=final_response))
    
    return conversation


def create_database_conversation(data: Dict):
    
    conversation = []
    
    user_query = data.get("request_content", "")
    upload_files = data.get("required_input_file_names", [])
    
    user_input_info = f"The user query is: {user_query} "

    if upload_files:
        file_list = ", ".join(upload_files)  # Convert file list to string
        user_input_info += f" Uploaded files: {file_list}."  # Add file information

    conversation.append(HumanMessage(content=user_input_info))
    
    tasks = data["execution_plan"]

    for task in tasks:

        # Create tool call request message
        tool_call = ToolCall(
            id=f"call_{uuid.uuid4().hex[:8]}",
            name=task["tool_name"],
            args={d['name']: d['value'] for d in task["input_params"]},
        )
        ai_message = AIMessage(content=task["thought"], tool_calls=[tool_call])
        conversation.append(ai_message)


        tool_message = ToolMessage(
            content=json.dumps(task["expected_output"]),
            name=task["tool_name"],
            tool_call_id=tool_call["id"],
        )

        conversation.append(tool_message)


    expected_output = data.get("expected_output", "")
    
    file_list = ", ".join(expected_output)  # Convert file list to string
    final_response = f"Expected Output files: {file_list}."  # Add file information

    
    conversation.append(AIMessage(content=final_response))
    
    return conversation