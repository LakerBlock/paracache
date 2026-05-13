from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def enhance_contrast(  
    fileInput: Annotated[List[str], "Input image for contrast adjustment, specified as filenames."],  
    contrastLevel: Annotated[float, "Contrast modification factor, must be between 0 and 2. Default: 1."]  
) -> dict:  
    """  
    Enhance the contrast of the provided image(s) using a specified contrast level.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "enhance-contrast",  
        "params": {  
            "fileInput": fileInput,  
            "contrastLevel": contrastLevel,  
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