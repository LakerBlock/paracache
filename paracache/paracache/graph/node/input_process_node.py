import httpx
from paracache.core.logging import get_logger
from paracache.graph.state import SystemState
from paracache.utils.user_uid import set_user_uid
from paracache.utils.request_timeout import set_start_time
from ..config import USER_URL

logger = get_logger(__name__)

def input_process_node(state: SystemState) -> dict:
    """Process user input and manage file upload and session information.

    This method is responsible for interacting with backend APIs, creating user sessions, uploading files and getting file information in sessions.
    This method is suitable for LangGraph node workflows, aiming to combine user queries and uploaded files
    to achieve information enhancement and tool lookup through backend API interactions.

    Args:
        state (dict): State information containing uploaded files and user queries, example:
            {
                "upload_files": ["path/to/file1.pdf", "path/to/file2.pdf"],
                "user_query": "What is the weather today?"
            }

    Returns:
        dict: Updated state information including session ID and uploaded file list.
        Example:
            {
                "uid": "5f3ac333-79dd-4f1c-bfd4-7cb8027c666d",
                "session_files": ["file1.pdf", "file2.pdf"]
            }

    Raises:
        httpx.HTTPStatusError: Exception that may be thrown during API request process.

    Example:
        >>> state = {
        >>>     "upload_files": ["path/to/file1.pdf", "path/to/file2.pdf"],
        >>>     "user_query": "What tools are available?"
        >>> }
        >>> result = input_process_node(state)
        >>> print(result)
    """
    user_url = USER_URL
    
    set_start_time()

    # Create new user session
    try:
        with httpx.Client(timeout = 30) as client:
            response = client.post(f"{user_url}/create_session")
            response.raise_for_status()  # Ensure request success
            uid = response.json().get('uid')
            set_user_uid(uid=uid)
            
            logger.info(f"Session created with uid: {uid}.")
    except httpx.RequestError as e:
        logger.error(f"Failed to create session: {e}")
        raise  # Raise exception for caller to handle

    # Upload files
    upload_files = state.get("upload_files", [])
    with httpx.Client(timeout = 100) as client:  # Manage Client instance uniformly externally
        for upload_file in upload_files:
            try:
                with open(upload_file, 'rb') as file:  # Read files one by one each time
                    files = {'file': (upload_file, file)}  # Set file tuple: filename + file object
                    params = {'uid': uid}
                    response = client.post(f"{user_url}/upload", files=files, params=params)
                    response.raise_for_status()  # Ensure request success
                    logger.info(f"File '{upload_file}' uploaded successfully: {response.json()}.")
            except (IOError, httpx.RequestError) as e:
                logger.error(f"Failed to upload file '{upload_file}': {e}")
                continue  # Ignore current file error, continue to next one

    # Get user session information
    try:
        with httpx.Client(timeout = 10) as client:
            session_info = client.get(f"{user_url}/user_session_info/{uid}")
            session_info.raise_for_status()  # Ensure request success
            session_data = session_info.json()
            if session_data is None:
                logger.error("Session info response is None")
                file_map = {}
            else:
                file_map = session_data.get('file_map', {})
            logger.info(f"Session info retrieved: {session_data}")  # Record session information
    except httpx.RequestError as e:
        logger.error(f"Failed to retrieve session info: {e}")
        raise  # Raise exception for caller to handle

    # Extract uploaded file names
    session_files = list(set(file_map.keys()))  # Deduplicate, keep only file names

    # Update state information
    state_update = {
        "uid": uid,  # Returned session ID
        "session_files": session_files,  # Returned uploaded file list
    }

    return state_update  # Return updated state information