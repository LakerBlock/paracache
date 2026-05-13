from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def merge_video(  
    fileInput: Annotated[List[str], "Input files to be operated."],  
    transitionType: Annotated[str, "Type of transition between videos. Options: 'NONE', 'FADE', 'CROSSFADE'. Default: 'NONE'."],  
    transitionDuration: Annotated[float, "Duration of transition in seconds. Default: 1.0."],  
    outputFormat: Annotated[str, "Format of output video. Options: 'MP4', 'AVI', 'MOV', 'WEBM', 'MKV'. Default: 'MP4'."]  
) -> dict:  
    """  
    Combine multiple video files into a single video.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "merge-video",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "transitionType": transitionType,  
            "transitionDuration": transitionDuration,  
            "outputFormat": outputFormat  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}