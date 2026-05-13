from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_convolution(  
    fileInput: Annotated[List[str], "Input image for convolution, specified as filenames."],  
    kernelType: Annotated[str, "Convolution kernel type. Options: 'SHARPEN', 'BLUR', 'EDGE_ENHANCE', 'EMBOSS', 'GAUSSIAN_BLUR', 'MOTION_BLUR'. Required."],  
    kernelSize: Annotated[int, "Size of convolution kernel. Options: 3, 5, 7. Default: 3."]  
) -> dict:  
    """  
    Applies advanced image convolution filters to the provided input image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-convolution",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "kernelType": kernelType,  
            "kernelSize": kernelSize,  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}  
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}