from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def split_audio(  
    fileInput: Annotated[List[str], "Input audio file to be segmented."],  
    segmentDuration: Annotated[float, "Duration in seconds for each segment."],  
    overlapDuration: Annotated[float, "Optional overlap duration in seconds between segments. Default: 0.0."]  
) -> dict:  
    """  
    Split an audio file into segments of a specified duration.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "split-audio",  
        "params": {  
            "fileInput": fileInput,  
            "segmentDuration": segmentDuration,  
            "overlapDuration": overlapDuration,  
            FILE_KEY_NAME: "fileInput",  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}  
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}