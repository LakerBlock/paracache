from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def create_video_thumbnail(  
    fileInput: Annotated[List[str], "Input video file to create thumbnail from."],  
    timeOffset: Annotated[float, "Time in seconds to capture thumbnail (negative values for percentage from end). Default: 0.0."],  
    width: Annotated[int, "Width of thumbnail in pixels (0 for auto). Default: 0."],  
    height: Annotated[int, "Height of thumbnail in pixels (0 for auto). Default: 0."],  
    imageFormat: Annotated[str, "Output image format. Options: 'JPG', 'PNG', 'WEBP'. Default: 'JPG'."]  
) -> dict:  
    """  
    Generate thumbnail image from video.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "create-video-thumbnail",  
        "params": {  
            "fileInput": fileInput,  
            "timeOffset": timeOffset,  
            "width": width,  
            "height": height,  
            "imageFormat": imageFormat,  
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