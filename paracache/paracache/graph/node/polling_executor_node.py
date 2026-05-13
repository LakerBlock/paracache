import asyncio
import re
from typing import Any, Dict, List, Optional, Union

import httpx

from paracache.core.logging import get_logger
from paracache.graph.state import SystemState
from paracache.tool_system.tool_warehouse import load_tools

from ..config import (EXECUTOR_FAILURE_WAIT_TIME, EXECUTOR_MAX_LOOP,
                      EXECUTOR_SLEEP_TIME, USER_URL)

logger = get_logger(__name__)


def parse_placeholders_in_string(  
    text: str,  
    completed_responses: Dict[int, Dict[str, Any]],  
    allowed_task_id_min: int  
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
    for (ref_id_str, field) in matches:  
        ref_task_id = int(ref_id_str)  
        if ref_task_id < allowed_task_id_min:  
            return False  # Invalid reference
        if ref_task_id not in completed_responses or field not in completed_responses[ref_task_id]:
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
    allowed_task_id_min: int  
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
            parsed = parse_placeholders_in_string(val, completed_responses, allowed_task_id_min)  
            if parsed is False:  
                return False  # If parsing fails, return False
            resolved[key] = parsed  
        elif isinstance(val, list):  
            new_list = []  
            for item in val:  
                if isinstance(item, str):  
                    parsed_item = parse_placeholders_in_string(item, completed_responses, allowed_task_id_min)  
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
            sub_resolved = resolve_input_params(val, completed_responses, allowed_task_id_min)  
            if sub_resolved is False:  
                return False  # If parsing fails, return False
            resolved[key] = sub_resolved  
        else:  
            resolved[key] = val  

    return resolved  


async def sync_executor_node(state: SystemState):  
    """Main function for executing parallel tasks.

    This function gets tasks from state and executes them asynchronously. Starts new tasks after task dependencies are resolved, until all tasks are completed or failure occurs.

    Args:
        state (Dict[str, Any]): State dictionary containing tasks, tools and other information.

    Returns:
        Dict[str, Any]: Dictionary containing execution results for each task.
    """
    tasks = state["tasks"]  
    available_tools = state["available_tools"]  
    tools = load_tools(tool_names=available_tools)
    
    replan_thoughts = state.get("replan_thoughts", [])  
    
    # Get replanning start task ID
    start_task_id = replan_thoughts[-1]["plan_after_task_id"] + 1 if replan_thoughts else 1  

    logger.info(f'Start to execute tasks since task {start_task_id}.')  

    # Build tool index
    tool_registry = {tool.name: tool for tool in tools}  

    completed_responses = {}  
    # Only initialize status of new tasks
    task_done = {task["id"]: False for task in tasks if task["id"] >= start_task_id}  
    task_running = {task["id"]: False for task in tasks if task["id"] >= start_task_id}  
    running_tasks = {}  

    final_status = "running"  
    max_loops = EXECUTOR_MAX_LOOP  
    loop_count = 0  

    async def execute_single_task(task: Dict[str, Any], params: Dict[str, Any]) -> Dict[str, Any]:  
        """Asynchronously execute a single task and return the result.

        Args:
            task (Dict[str, Any]): Task dictionary.
            params (Dict[str, Any]): Task parameters.

        Returns:
            Dict[str, Any]: Task execution result dictionary.
        """
        tool_name = task["tool_name"]  
        tool = tool_registry.get(tool_name)  

        if not tool:  
            return {  
                "status": "fail",  
                "message": f"No tool found for '{tool_name}'"  
            }  

        start_time = asyncio.get_event_loop().time()  
        try:  
            logger.info(f"Invoking tool: {tool_name}, with params: {params}")  
            result = await tool.ainvoke(params)  
        except Exception as e:  
            result = {  
                "status": "fail",  
                "message": f"Exception in tool '{tool_name}': {str(e)}"  
            }  

        end_time = asyncio.get_event_loop().time()  
        task["response"] = result  
        task["execute_time"] = round(end_time - start_time, 3)  
        logger.info(f'Task finished with duration time: {task["execute_time"]}. Response: {result}')  
        return result  

    while loop_count < max_loops:  
        loop_count += 1  
        logger.info(f'--- Loop {loop_count} ---')  # Log current loop count
        finished_tasks = []

        # Check completion status of new tasks
        for tid, task_obj in list(running_tasks.items()):  
            if task_obj.done():  
                logger.info(f'Task {tid} is done. Processing result...')  
                try:  
                    result = task_obj.result()  
                    task_running[tid] = False  
                    task_done[tid] = True  

                    if result.get("status") == "fail":  
                        completed_responses[tid] = result  # Record failure response
                        logger.error(f'Task {tid} failed: {result["message"]}')  
                    else:  
                        completed_responses[tid] = {  
                            "status": result["status"],  
                            "message": result.get("message", ""),  
                            "output_files": result.get("output_files", []),  
                        }  
                        logger.info(f'Task {tid} succeeded: {completed_responses[tid]}')  

                    finished_tasks.append(tid)  

                except Exception as e:  
                    logger.error(f'Error retrieving result for task {tid}: {str(e)}')  
                    completed_responses[tid] = {  
                        "status": "fail",  
                        "message": f"Error retrieving result: {str(e)}"  
                    }  
                    task_running[tid] = False  
                    task_done[tid] = True  
                    finished_tasks.append(tid)  

        for tid in finished_tasks:  
            del running_tasks[tid]  

        # Check status of failed tasks
        if loop_count > 1:  # Ensure checking new tasks after existing tasks are completed
            logger.info("Checking task statuses for failures...")  
            for t in tasks:  
                if t["id"] < start_task_id:  # Only record status of new tasks
                    continue  
                task_id = t["id"]  
                task_status = t.get("response", {}).get("status", "not executed")  
                done_status = task_done.get(task_id, False)  # Use .get() method to avoid KeyError
                logger.info(f"Task {task_id} status: {task_status}, done: {done_status}")  

            # Log the state of task_done and completed_responses before the failure check  
            logger.info(f"Current task_done: {task_done}")  
            logger.info(f"Current completed_responses: {completed_responses}")  

            any_fail = any(  
                t.get("response", {}).get("status") == "fail" for t in tasks if t["id"] >= start_task_id  
            )  

            if any_fail:  
                logger.error("One or more new tasks have failed. Waiting for running tasks to finish...")  

                # Delay wait to ensure running tasks have chance to complete
                if running_tasks:  
                    await asyncio.sleep(EXECUTOR_FAILURE_WAIT_TIME)  
                    finished_all = await asyncio.gather(  
                        *running_tasks.values(),  
                        return_exceptions=True  
                    )  
                    # Collect all return results and process them
                    for idx, (tid, task_obj) in enumerate(running_tasks.items()):
                        # Process execution results
                        try:  
                            gather_result = finished_all[idx]  
                            task_running[tid] = False  
                            task_done[tid] = True  

                            if isinstance(gather_result, Exception):  
                                completed_responses[tid] = {  
                                    "status": "fail",  
                                    "message": f"Exception in gather: {str(gather_result)}"  
                                }  
                                logger.error(f"Task {tid} failed in gather: {str(gather_result)}")  
                            else:  
                                if gather_result.get("status") == "fail":  
                                    completed_responses[tid] = gather_result  
                                    logger.error(f"Task {tid} failed: {gather_result['message']}")  
                                else:  
                                    completed_responses[tid] = {  
                                        "status": gather_result["status"],  
                                        "message": gather_result.get("message", ""),  
                                        "output_files": gather_result.get("output_files", []),  
                                    }  
                                    logger.info(f"Task {tid} succeeded: {completed_responses[tid]}")  
                        except Exception as e:  
                            completed_responses[tid] = {  
                                "status": "fail",  
                                "message": f"Error retrieving gather result: {str(e)}"  
                            }  
                            logger.error(f"Error retrieving gather result for task {tid}: {str(e)}")  
                        # finally:  
                        #     # Remove from running tasks
                        #     finished_tasks.append(tid)  

                # After completion processing, mark all unfinished tasks as failed
                for t in tasks:  
                    if t["id"] >= start_task_id and not task_done.get(t["id"], False):  
                        t["response"] = {  
                            "status": "fail",  
                            "message": "Task cannot be executed due to previous task failure."  
                        }  

                final_status = "fail"  
                logger.info("Exiting loop due to task failure.")  
                break   

        # Check if all completed successfully
        all_done = all(task_done.values())  
        all_success = all(t.get("response", {}).get("status") == "success" for t in tasks if t["id"] >= start_task_id)  
        
        # Log the status before the final success check  
        logger.info(f"All done status: {all_done}, All success status: {all_success}")  

        if all_done and all_success:  
            final_status = "success"  
            logger.info('All tasks completed successfully.')  
            break  

        elif all_done and not all_success:
            final_status = "fail"  
            logger.info('All tasks completed but failed.')  
            break   

        # Try to start new tasks, but don't start new tasks after task failure
        if final_status == "running":  
            for task in tasks:  
                tid = task["id"]  
                if tid < start_task_id or task_done[tid] or task_running[tid]:  
                    continue  

                logger.debug(f"Checking if task {tid} is ready to run...")  
                input_params = task.get("input_params", {})  
                resolved_params = resolve_input_params(input_params, completed_responses, start_task_id)  

                if resolved_params is not False:  
                    task["input_params"] = resolved_params  
                    logger.info(f"Resolved parameters for task {tid}: {resolved_params}")  
                    task_running[tid] = True  
                    async_task = asyncio.create_task(execute_single_task(task, resolved_params))  
                    running_tasks[tid] = async_task  
                    logger.info(f'Task {tid} has been started.')  

        # Check if entering infinite loop
        if not running_tasks and not all_done:  
            logger.error("No running tasks and not all tasks are done. Exiting...")  
            final_status = "fail"  
            break  

        await asyncio.sleep(EXECUTOR_SLEEP_TIME)  

    for task in tasks:  
        if task["id"] >= start_task_id and not task_done.get(task["id"], False):  
            # Only handle failure cases of new tasks
            task["response"] = {  
                "status": "fail",  
                "message": "Task cannot be executed due to unresolved dependencies from previous tasks."  
            }  

    logger.info(f"Executor finished with status: {final_status}")    
    
    
    # Get user session information
    user_url = USER_URL
    uid = state["uid"]
    try:
        # Use httpx to send asynchronous request
        with httpx.Client(timeout = 30) as client:
            response = client.get(f"{user_url}/user_session_info/{uid}")
            response.raise_for_status()  # Ensure request success
            file_map = response.json().get('file_map', {})
            logger.info(f"Session info retrieved: {response.json()}")  # Record session information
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