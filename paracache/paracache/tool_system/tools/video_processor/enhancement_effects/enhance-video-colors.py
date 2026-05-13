from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def enhance_video_colors(  
    fileInput: Annotated[List[str], "Input video file to enhance."],  
    brightness: Annotated[float, "Brightness adjustment (-1.0 to 1.0). Default: 0.0."],  
    contrast: Annotated[float, "Contrast adjustment (-1.0 to 1.0). Default: 0.0."],  
    saturation: Annotated[float, "Saturation adjustment (-1.0 to 1.0). Default: 0.0."]  
) -> dict:  
    """  
    Enhance video colors and apply color correction.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "enhance-video-colors",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "brightness": brightness,  
            "contrast": contrast,  
            "saturation": saturation  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}