import httpx
import os
import zipfile
from paracache.core.logging import get_logger
from paracache.graph.state import SystemState
from ..config import USER_URL

logger = get_logger(__name__)

def output_node(state: SystemState) -> dict:
    """Detailed method for processing output file nodes.

    Based on given state, extract data from analysis output, process files and send request to end user session.

    Args:
        state (dict): Contains state information needed for processing, including output folder path, analysis output, user ID, etc.

    Returns:
        dict: Contains final response information.

    Raises:
        KeyError: This exception will be raised if required keys are not found in state.
        Exception: Other exceptions that may occur during processing.

    Example:
        >>> state = {
                'output_folder_path': '/path/to/output',
                'analyst_output': {'response': 'Processing completed.', 'message': {'output_files': ['file1.txt', 'file2.txt']}},
                'uid': 'user123'
            }
        >>> output = output_node(state)
        >>> print(output['final_response'])
        "The final response is: Processing completed."
    """  

    # Get output folder path and analysis output
    output_folder_path = state.get('output_folder_path', "")
    return_message = state['analyst_output']

    uid = state['uid'] 
    user_url = USER_URL

    # Check status, ensure output file list is not empty and folder path exists
    output_files = return_message['message'].get('output_files', [])
    if output_files and output_folder_path:
        # Logic to get result files, obtain compressed files by calling new interface
        try:
            logger.info(f"Requesting result files for uid {uid}: {output_files}")

            # Increase timeout to ensure all files can complete processing
            with httpx.Client(timeout=300) as client:
                response = client.post(f"{user_url}/result", json={
                    "uid": uid,
                    "filenames": output_files
                })
                response.raise_for_status()  # Ensure request success

                logger.info(f"Successfully got result file, header is {response.headers}")
                zip_path = os.path.join(output_folder_path, 'results.zip')
                with open(zip_path, 'wb') as f:
                    f.write(response.content)

                # Extract files and delete compressed file
                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                    zip_ref.extractall(output_folder_path)

                os.remove(zip_path)  # Delete compressed file
                logger.info(f"Result files extracted successfully to {output_folder_path}")

        except httpx.HTTPStatusError as e:
            logger.error(f"Failed to get result files: {e}")
            # Even if file retrieval fails, still try to end session
        except Exception as e:
            logger.error(f"Unexpected error getting result files: {e}")
            # Even if file retrieval fails, still try to end session

    else:
        logger.info("No output files to process or folder path is missing.")
        

    try:
        # Send request to end user session
        logger.info(f"Ending session for uid {uid}")
        with httpx.Client(timeout=60) as client:
            response_end = client.post(f"{user_url}/end_session", params={"uid": uid})
            response_end.raise_for_status()  # Ensure request success

            logger.info("The session at backend ended successfully.")
    except httpx.HTTPStatusError as e:
        logger.error(f"Failed to end session for user {uid}, error: {e}")
        # Don't throw exception because main task is completed
    except Exception as e:
        logger.error(f"Unexpected error ending session for user {uid}: {e}")
        # Don't throw exception because main task is completed

    final_response = f"The final response is: {return_message['message']['response']}"
    output_files = return_message['message'].get('output_files', [])
    if output_files:
        output_file_str = f' The output files include: {", ".join(output_files)}'
        final_response += output_file_str
    
    return {"final_response": final_response}