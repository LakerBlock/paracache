from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_color_tint(  
    fileInput: Annotated[List[str], "Input image for color tinting, specified as filenames."],  
    tintColor: Annotated[str, "Hexadecimal color code for tinting, must match the pattern ^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$."],  
    intensity: Annotated[float, "Tinting color intensity, must be between 0 and 1. Default: 0.5."]  
) -> dict:  
    """  
    Applies an artistic color tint to the provided image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-color-tint",  
        "params": {  
            "fileInput": fileInput,  
            "tintColor": tintColor,  
            "intensity": intensity,  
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