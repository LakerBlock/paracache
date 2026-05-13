from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def resize_video(  
    fileInput: Annotated[List[str], "Input video file to resize."],  
    width: Annotated[int, "Target width in pixels."],  
    height: Annotated[int, "Target height in pixels."],  
    preserveAspectRatio: Annotated[bool, "Whether to maintain original aspect ratio. Default: true."],  
    resizeMethod: Annotated[str, "Method to use when resizing. Options: 'SCALE', 'CROP', 'LETTERBOX', 'STRETCH'. Default: 'SCALE'."]  
) -> dict:  
    """  
    Resize video dimensions while optionally maintaining aspect ratio.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "resize-video",  
        "params": {  
            "fileInput": fileInput,  
            "width": width,  
            "height": height,  
            "preserveAspectRatio": preserveAspectRatio,  
            "resizeMethod": resizeMethod,  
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