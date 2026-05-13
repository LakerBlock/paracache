
from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def rotate_hue(  
    fileInput: Annotated[List[str], "Input image for hue transformation, specified as filenames."],  
    hueAngle: Annotated[float, "Color hue rotation angle, must be between 0 and 360."]  
) -> dict:  
    """  
    Rotate the hue of the input image by a specified angle.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "rotate-hue",  
        "params": {  
            "fileInput": fileInput,  
            "hueAngle": hueAngle,  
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