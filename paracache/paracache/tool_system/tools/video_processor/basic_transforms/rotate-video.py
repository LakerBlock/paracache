from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def rotate_video(  
    fileInput: Annotated[List[str], "Input video file to rotate or flip."],  
    rotationAngle: Annotated[int, "Rotation angle in degrees (90, 180, 270). Default: 90."],  
    flipHorizontal: Annotated[bool, "Flip video horizontally. Default: false."],  
    flipVertical: Annotated[bool, "Flip video vertically. Default: false."]  
) -> dict:  
    """  
    Rotate or flip the video.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "rotate-video",  
        "params": {  
            "fileInput": fileInput,  
            "rotationAngle": rotationAngle,  
            "flipHorizontal": flipHorizontal,  
            "flipVertical": flipVertical,  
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