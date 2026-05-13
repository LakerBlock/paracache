from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def framerate_video(  
    fileInput: Annotated[List[str], "Input video file to process."],  
    targetFps: Annotated[float, "Target frames per second (e.g., 24, 30, 60)."],  
    interpolationMethod: Annotated[str, "Method to use for frame interpolation. Options: 'DUPLICATE', 'BLEND'. Default: 'BLEND'."]  
) -> dict:  
    """  
    Convert video to different frame rate.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "framerate-video",  
        "params": {  
            "fileInput": fileInput,  
            "targetFps": targetFps,  
            "interpolationMethod": interpolationMethod,  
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