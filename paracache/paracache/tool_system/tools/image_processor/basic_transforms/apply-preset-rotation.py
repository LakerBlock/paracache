from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_preset_rotation(  
    fileInput: Annotated[List[str], "Input image file for preset rotation. Required."],  
    rotation: Annotated[str, "Preset rotation direction. Must be one of: '90_CLOCKWISE', '90_COUNTERCLOCKWISE', '180_DEGREES', 'FLIP_HORIZONTAL', 'FLIP_VERTICAL'. Required."]  
) -> dict:  
    """  
    Applies preset angle rotations to the provided image file.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-preset-rotation",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "rotation": rotation  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}  
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}