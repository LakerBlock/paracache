import asyncio
from datetime import datetime
import time
import re
from typing import Any, Dict, List, Optional, Union

import httpx

from paracache.core.logging import get_logger
from paracache.graph.state import SystemState
from paracache.tool_system.tool_warehouse import load_tools
from paracache.utils.request_timeout import set_timeout, get_start_time
from ..config import (
    EXECUTOR_FAILURE_WAIT_TIME,
    EXECUTOR_TOTAL_TIME,
    USER_URL,
)

logger = get_logger(__name__)




def parse_placeholders_in_string(
    text: str, completed_responses: Dict[int, Dict[str, Any]], allowed_task_id_min: int
) -> Union[str, List[str], False]:
    """Parse placeholders in the given string.

    Supported placeholder format is $number.field$, where field can be:
    - message: returns "task x output message: <message>"
    - output_files: merges and returns file list.

    Returns False if dependencies are not executed or do not exist.

    Args:
        text (str): Input string that may contain placeholders.
        completed_responses (Dict[int, Dict[str, Any]]): Dictionary of completed task responses.
        allowed_task_id_min (int): Minimum allowed task ID.

    Returns:
        Union[str, List[str], False]: Replaced string, list of multiple files, or False indicating parsing failure.
    """
    pattern = r"\$(\d+)\.(message|output_files)\$"
    matches = re.findall(pattern, text)

    if not matches:
        return text  # If no placeholders found, return original string

    # Check validity of references
    for ref_id_str, field in matches:
        ref_task_id = int(ref_id_str)
        if ref_task_id < allowed_task_id_min:
            return False  # Invalid reference
        if (
            ref_task_id not in completed_responses
            or field not in completed_responses[ref_task_id]
        ):
            return False  # Dependencies not executed or field does not exist

    # Determine unique fields
    unique_fields = set(fld for _, fld in matches)
    if len(unique_fields) == 1:
        field_type = unique_fields.pop()
        if field_type == "message":
            current_str, replaced_str, last_idx = text, "", 0
            for match_obj in re.finditer(pattern, text):
                ref_task_id = int(match_obj.group(1))
                start, end = match_obj.span()
                replaced_str += current_str[last_idx:start]
                msg = completed_responses[ref_task_id]["message"]
                replaced_str += f"task {ref_task_id} output message: {msg}"
                last_idx = end
            replaced_str += current_str[last_idx:]
            return replaced_str

        elif field_type == "output_files":
            files_combined = []
            for match_obj in re.finditer(pattern, text):
                ref_task_id = int(match_obj.group(1))
                ofiles = completed_responses[ref_task_id]["output_files"]
                if not isinstance(ofiles, list):
                    return False
                files_combined.extend(ofiles)
            return files_combined
    else:
        return False  # Return False when both message and output_files appear


def resolve_input_params(
    input_params: Dict[str, Any],
    completed_responses: Dict[int, Dict[str, Any]],
    allowed_task_id_min: int,
) -> Optional[Dict[str, Any]]:
    """Parse placeholders in input parameters and replace them based on completed responses.

    Args:
        input_params (Dict[str, Any]): Input parameter dictionary that may contain placeholders.
        completed_responses (Dict[int, Dict[str, Any]]): Dictionary of completed task responses.
        allowed_task_id_min (int): Minimum allowed task ID.

    Returns:
        Optional[Dict[str, Any]]: Replaced input parameter dictionary, or False if parsing failed.
    """
    if input_params is None:
        return None  # If input_params is None, return None directly

    resolved = {}
    for key, val in input_params.items():
        if isinstance(val, str):
            parsed = parse_placeholders_in_string(
                val, completed_responses, allowed_task_id_min
            )
            if parsed is False:
                return False  # If parsing fails, return False
            resolved[key] = parsed
        elif isinstance(val, list):
            new_list = []
            for item in val:
                if isinstance(item, str):
                    parsed_item = parse_placeholders_in_string(
                        item, completed_responses, allowed_task_id_min
                    )
                    if parsed_item is False:
                        return False  # If parsing fails, return False
                    if isinstance(parsed_item, list):
                        new_list.extend(parsed_item)
                    else:
                        new_list.append(parsed_item)
                else:
                    new_list.append(item)
            resolved[key] = new_list
        elif isinstance(val, dict):
            sub_resolved = resolve_input_params(
                val, completed_responses, allowed_task_id_min
            )
            if sub_resolved is False:
                return False  # If parsing fails, return False
            resolved[key] = sub_resolved
        else:
            resolved[key] = val

    return resolved


async def execute_single_task(
    queue: asyncio.Queue,
    task: Dict[str, Any],
    params: Dict[str, Any],
    tool_registry: Dict,
) -> Dict[str, Any]:
    """Asynchronously execute a single task and return the result.

    Args:
        queue (asyncio.Queue): Queue for saving and sharing task results.
        task (Dict[str, Any]): Task dictionary.
        params (Dict[str, Any]): Task parameters.

    Returns:
        Dict[str, Any]: Task execution result dictionary.
    """
    tool_name = task["tool_name"]
    tool = tool_registry.get(tool_name)

    if not tool:
        result = {"status": "fail", "message": f"No tool found for '{tool_name}'"}
        await queue.put((task["id"], result))  # Put task ID and result into queue
        return result

    start_time = asyncio.get_event_loop().time()

    try:
        logger.info(f"Invoking tool: {tool_name}, with params: {params}")
        result = await tool.ainvoke(params)
    except Exception as e:
        result = {
            "status": "fail",
            "message": f"Exception in tool '{tool_name}': {str(e)}",
        }

    end_time = asyncio.get_event_loop().time()
    task["response"] = result
    task["execute_time"] = round(end_time - start_time, 3)
    # logger.info(
    #     f'Task finished with duration time: {task["execute_time"]}. Response: {result}'
    # )

    # Update placeholders with actual results
    await queue.put((task["id"], result))  # Put task ID and final result into queue
    return result

async def sync_executor_node(state: Dict[str, Any]):
    """Main function for executing parallel tasks using queue."""

    tasks = state["tasks"]
    available_tools = state["available_tools"]
    tools = load_tools(tool_names=available_tools)

    replan_thoughts = state.get("replan_thoughts", [])
    start_task_id = (
        replan_thoughts[-1]["plan_after_task_id"] + 1 if replan_thoughts else 1
    )

    logger.info(f"Start to execute tasks since task {start_task_id}.")

    tool_registry = {tool.name: tool for tool in tools}

    completed_responses = {}
    task_done = {task["id"]: False for task in tasks if task["id"] >= start_task_id}
    task_running = {}
    task_queue = asyncio.Queue()

    total_timeout = EXECUTOR_TOTAL_TIME
    wait_timeout = EXECUTOR_FAILURE_WAIT_TIME
    start_time = get_start_time()  # Record start time
    logger.info(f"Execution started at: {start_time}")
    any_failure = False

    while True:
        # print(total_timeout,type(total_timeout), datetime.now(), type(datetime.now()), start_time, type(start_time))
        remaining_time = total_timeout - (time.time() - start_time)
        set_timeout(remaining_time)
        
        logger.debug(f"Remaining time for execution: {remaining_time:.1f} seconds")
        logger.debug(f"Task status - Done: {sum(task_done.values())}/{len(task_done)}, Running: {len(task_running)}")

        if remaining_time <= 0:
            logger.error("Total timeout occurred! Processing remaining tasks...")
            break

        # Drive ready tasks into queue
        for task in tasks:
            tid = task["id"]
            if tid < start_task_id or task_done.get(tid) or tid in task_running:
                continue

            input_params = task.get("input_params", {})
            resolved_params = resolve_input_params(
                input_params, completed_responses, start_task_id
            )

            if resolved_params is not False:
                task_running[tid] = True
                task["input_params"] = resolved_params
                logger.info(f"Resolved parameters for task {tid}: {resolved_params}")  
                asyncio.create_task(execute_single_task(task_queue, task, resolved_params, tool_registry))

        # Monitor task completion
        try:
            completed_task_id, result = await asyncio.wait_for(task_queue.get(), timeout=remaining_time)
            logger.info(f"Task {completed_task_id} completed. Result: {result}")

            task_done[completed_task_id] = True  # Mark task as completed
            del task_running[completed_task_id]
            completed_responses[completed_task_id] = result  # Collect results

            # Check if task failed
            if result.get("status") == "fail":
                logger.error(f"Task {completed_task_id} failed with message: {result.get('message', 'No error message')}")
                logger.error(f"Task {completed_task_id} failed. Initiating failure handling...")
                any_failure = True  # Mark failure status

        except asyncio.TimeoutError:
            logger.error("Timeout while waiting for a task to complete.")
            break  # Exit loop


        if any_failure:
            logger.error(
                "One or more tasks have failed. Waiting for running tasks to finish..."
            )
            # Wait for a while to complete running tasks
            
            start_handle_fail_time = datetime.now()
            
            while True:
                fail_wait_remaining_time = wait_timeout - (datetime.now() - start_handle_fail_time).total_seconds()
                if fail_wait_remaining_time <= 0:
                    logger.error("Failure handle timeout occurred! Force exit.")
                    break
                
                if not task_running:  # More pythonic empty dictionary check
                    logger.info("All running tasks finished.")
                    break
                
                try:
                    completed_task_id, result = await asyncio.wait_for(task_queue.get(), timeout=fail_wait_remaining_time)
                    logger.info(f"Task {completed_task_id} completed. Result: {result}")
                    task_done[completed_task_id] = True  # Mark task as completed
                    del task_running[completed_task_id]  # Fix: use correct variable name
                    completed_responses[completed_task_id] = result  # Collect results
                except asyncio.TimeoutError:
                    running_tasks = list(task_running.keys())
                    logger.error(f"Failure handle timeout occurred! Force exit. Still running tasks: {running_tasks}")
                    break  # Exit loop

            # Clean up running tasks
            for task in tasks:
                if task["id"] >= start_task_id and not task_done.get(task["id"], False):
                    task["response"] = {
                        "status": "fail",
                        "message": "Task marked as failed due to previous task failure.",
                    }
            break
                    
        # Check if all tasks are completed
        if all(task_done.values()):
            logger.info("All tasks have been successfully completed.")
            break

    # Handle incomplete tasks
    for task in tasks:
        if time.time() - start_time > total_timeout:
            task["response"] = {
                "status": "fail",
                "message": "Task cannot be executed due to total timeout. Task execution fail.",
            }
            continue
        elif task["id"] >= start_task_id and not task_done.get(task["id"], False):
            task["response"] = {
                "status": "fail",
                "message": "Task cannot be executed due to unresolved dependencies from previous tasks.",
            }

    final_status = "success" if all(task_done.values()) else "fail"
    logger.info(f"Executor finished with status: {final_status}")
    
    
    # Get user session information
    user_url = USER_URL
    uid = state["uid"]
    try:
        # Use httpx to send asynchronous request
        with httpx.Client(timeout = 10) as client:
            response = client.get(f"{user_url}/user_session_info/{uid}")
            response.raise_for_status()  # Ensure request success
            response_data = response.json()
            if response_data is None:
                logger.error("Session info response is None")
                file_map = {}
            else:
                file_map = response_data.get('file_map', {})
            logger.info(f"Session info retrieved: {response_data}")  # Record session information
    except httpx.RequestError as e:  
        logger.error(f"Failed to retrieve session info: {e}")  
        raise  # Raise exception for caller to handle

    # Extract uploaded file names
    session_files = list(set(file_map.keys()))  # Deduplicate, keep only file names

    # Define return dictionary
    response = {"tasks": tasks}

    # If session_files is not empty, add session_files attribute
    if session_files:
        response["session_files"] = session_files

    return response


def executor_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Entry function for synchronously executing parallel tasks.

    This function calls asynchronous task execution function and returns results when appropriate.

    Args:
        state (Dict[str, Any]): State dictionary containing tasks, tools and other information.

    Returns:
        Dict[str, Any]: Dictionary containing execution results for each task.
    """
    return asyncio.run(sync_executor_node(state))
