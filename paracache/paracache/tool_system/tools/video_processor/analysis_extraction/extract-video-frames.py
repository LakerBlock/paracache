from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def extract_video_frames(  
    fileInput: Annotated[List[str], "Input video file to extract frames from."],  
    frameRate: Annotated[float, "Rate of frame extraction (frames per second, 0 for keyframes only). Default: 1.0."],  
    startTime: Annotated[float, "Start time in seconds. Default: 0.0."],  
    endTime: Annotated[float, "End time in seconds (0 for end of video). Default: 0.0."],  
    imageFormat: Annotated[str, "Output image format. Options: 'JPG', 'PNG', 'WEBP'. Default: 'JPG'. "],  
    imageQuality: Annotated[int, "Quality of output images (1-100). Default: 90."]  
) -> dict:  
    """  
    Extract frames from a video as an image sequence.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "extract-video-frames",  
        "params": {  
            "fileInput": fileInput,  
            "frameRate": frameRate,  
            "startTime": startTime,  
            "endTime": endTime,  
            "imageFormat": imageFormat,  
            "imageQuality": imageQuality,  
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