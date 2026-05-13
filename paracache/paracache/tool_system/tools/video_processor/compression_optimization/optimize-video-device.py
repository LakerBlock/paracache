from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def optimize_video_device(  
    fileInput: Annotated[List[str], "Input file to be operated."],  
    targetDevice: Annotated[str, "Target device category. Options: 'MOBILE', 'TABLET', 'TV', 'DESKTOP'. Required."],  
    maxResolution: Annotated[str, "Maximum resolution for optimized video. Options: '480p', '720p', '1080p', '2K', '4K'. Default: '1080p'."]  
) -> dict:  
    """  
    Optimize video for specific device playback.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "optimize-video-device",  
        "params": {  
            "fileInput": fileInput,  
            "targetDevice": targetDevice,  
            "maxResolution": maxResolution,  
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