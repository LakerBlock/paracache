from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def adjust_brightness(  
    fileInput: Annotated[List[str], "Input image for brightness modification, specified as filenames."],  
    brightnessLevel: Annotated[float, "Brightness scaling factor, must be between 0 and 2. Default: 1."]  
) -> dict:  
    """  
    Adjusts the brightness of the provided image(s) based on the specified brightness level.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "adjust-brightness",  
        "params": {  
            "fileInput": fileInput,  
            "brightnessLevel": brightnessLevel,  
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