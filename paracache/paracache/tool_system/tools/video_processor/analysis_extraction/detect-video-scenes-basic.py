from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def detect_video_scenes_basic(  
    fileInput: Annotated[List[str], "Input video file to analyze."],  
    threshold: Annotated[float, "Threshold for scene change detection (0.1-1.0). Default: 0.4."],  
    minSceneDuration: Annotated[float, "Minimum scene duration in seconds. Default: 1.0."]  
) -> dict:  
    """  
    Basic scene change detection using simple threshold analysis.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "detect-video-scenes-basic",  
        "params": {  
            "fileInput": fileInput,  
            "threshold": threshold,  
            "minSceneDuration": minSceneDuration,  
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