from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def split_video(  
    fileInput: Annotated[List[str], "Input video file to split."],  
    segmentDuration: Annotated[float, "Duration of each segment in seconds."],  
    overlapDuration: Annotated[float, "Overlap between segments in seconds. Default: 0.0."],  
    outputFormat: Annotated[str, "Format of output segments. Options: 'MP4', 'AVI', 'MOV', 'WEBM', 'MKV'. Default: 'MP4'."]  
) -> dict:  
    """  
    Split a video into multiple segments of equal duration.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "split-video",  
        "params": {  
            "fileInput": fileInput,  
            "segmentDuration": segmentDuration,  
            "overlapDuration": overlapDuration,  
            "outputFormat": outputFormat,  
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