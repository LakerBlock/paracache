from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def resize_by_percentage(  
    fileInput: Annotated[List[str], "Input image file to be percentage resized. Required."],  
    percentage: Annotated[float, "Percentage scale factor (between 10 and 500). Required. Minimum: 10, Maximum: 500."],  
    resizeMode: Annotated[str, "Resize scaling strategy. Options: 'SCALE', 'CROP', 'SMART_RESIZE'. Default: 'SCALE'."] = "SCALE"  
) -> dict:  
    """  
    Resize an image by a specified percentage scaling.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "resize-by-percentage",  
        "params": {  
            "fileInput": fileInput,  
            "percentage": percentage,  
            "resizeMode": resizeMode,  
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