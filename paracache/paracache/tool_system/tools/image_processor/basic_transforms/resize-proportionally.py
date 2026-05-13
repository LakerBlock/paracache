from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def resize_proportionally(  
    fileInput: Annotated[List[str], "Input image file to be resized proportionally."],  
    width: Annotated[int, "Target width in pixels for proportional resize."],  
    height: Annotated[int, "Target height in pixels for proportional resize."],  
    resizeMode: Annotated[str, "Resize algorithm to apply during image scaling. Options: 'SCALE', 'CROP', 'FILL', 'LETTERBOX', 'STRETCH', 'SMART_RESIZE'. Default: 'SCALE'."],  
    preserveAspectRatio: Annotated[bool, "Option to maintain original image aspect ratio during resize. Default: true."]  
) -> dict:  
    """  
    Resize image while maintaining proportional scaling.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "resize-proportionally",  
        "params": {  
            "fileInput": fileInput,  
            "width": width,  
            "height": height,  
            "resizeMode": resizeMode,  
            "preserveAspectRatio": preserveAspectRatio,  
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