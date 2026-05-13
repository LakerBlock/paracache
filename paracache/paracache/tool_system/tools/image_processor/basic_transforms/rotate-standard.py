
from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def rotate_standard(  
    fileInput: Annotated[List[str], "Input image file to be rotated."],  
    angle: Annotated[float, "Rotation angle in degrees. Must be between -360 and 360."],  
    backgroundColor: Annotated[str, "Background color for rotated areas. Default: 'transparent'."] = "transparent"  
) -> dict:  
    """  
    Standard image rotation.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "rotate-standard",  
        "params": {  
            "fileInput": fileInput,  
            "angle": angle,  
            "backgroundColor": backgroundColor,  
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