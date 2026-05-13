from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def add_noise_effect(  
    fileInput: Annotated[List[str], "Input image for noise application, specified as filenames."],  
    noiseType: Annotated[str, "Type of noise effect. Options: 'GAUSSIAN', 'SALT_PEPPER', 'FILM_GRAIN', 'DIGITAL_NOISE', 'MONOCHROME_GRAIN'. Default: 'GAUSSIAN'."] = "GAUSSIAN",  
    noiseIntensity: Annotated[float, "Noise effect strength, ranging from 0 to 1. Default: 0.3."] = 0.3  
) -> dict:  
    """  
    Apply noise and grain effect filters to the input image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "add-noise-effect",  
        "params": {  
            "fileInput": fileInput,  
            "noiseType": noiseType,  
            "noiseIntensity": noiseIntensity,  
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