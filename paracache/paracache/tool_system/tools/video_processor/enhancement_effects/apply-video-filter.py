from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_video_filter(  
    fileInput: Annotated[List[str], "Input video file to process."],  
    filterType: Annotated[str, "Type of filter to apply. Options: SEPIA, GRAYSCALE, BLUR, SHARPEN, NEGATIVE."],  
    filterIntensity: Annotated[float, "Intensity of filter effect (0.0-1.0). Default: 1.0."]  
) -> dict:  
    """  
    Apply visual filter effects to video.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-video-filter",  
        "params": {  
            "fileInput": fileInput,  
            "filterType": filterType,  
            "filterIntensity": filterIntensity,  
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