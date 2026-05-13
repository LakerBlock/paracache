from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_skew(  
    fileInput: Annotated[List[str], "Input image file to be skewed."],  
    xShear: Annotated[float, "Horizontal shear factor. Default: 0. Range: -2 to 2."],  
    yShear: Annotated[float, "Vertical shear factor. Default: 0. Range: -2 to 2."],  
    interpolationMethod: Annotated[str, "Interpolation method for transformation. Default: 'BILINEAR'. Options: 'NEAREST', 'BILINEAR', 'BICUBIC'."]  
) -> dict:  
    """  
    Applies a skew/shear transformation to the input image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-skew",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "xShear": xShear,  
            "yShear": yShear,  
            "interpolationMethod": interpolationMethod  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}