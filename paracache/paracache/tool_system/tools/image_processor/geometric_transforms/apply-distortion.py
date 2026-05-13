from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_distortion(  
    fileInput: Annotated[List[str], "Input image for distortion. Required. Filenames only."],  
    distortionType: Annotated[str, "Type of image distortion. Required. Options: WAVE, RIPPLE, SPHERIZE, PINCH, TWIRL."],  
    intensity: Annotated[float, "Distortion intensity. Optional. Range: 0 to 1. Default: 0.5."]  
) -> dict:  
    """  
    Apply complex image distortion to the provided image file.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-distortion",  
        "params": {  
            "fileInput": fileInput,  
            "distortionType": distortionType,  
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