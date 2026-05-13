from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def adjust_video_speed(  
    fileInput: Annotated[List[str], "Input video file to process."],  
    speedFactor: Annotated[float, "Speed multiplier (0.25 to 4.0, where 1.0 is original speed)."],  
    adjustAudioPitch: Annotated[bool, "Whether to adjust audio pitch with speed change. Default: true."]  
) -> dict:  
    """  
    Adjust playback speed of video.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "adjust-video-speed",  
        "params": {  
            "fileInput": fileInput,  
            "speedFactor": speedFactor,  
            "adjustAudioPitch": adjustAudioPitch,  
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