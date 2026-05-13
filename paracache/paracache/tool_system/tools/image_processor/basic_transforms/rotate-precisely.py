from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def rotate_precisely(  
    fileInput: Annotated[List[str], "Input image file for precise rotation. Required."],  
    angle: Annotated[float, "Rotation angle in degrees. Required. Range: -360 to 360."],  
    interpolationMethod: Annotated[str, "Interpolation method for rotation. Options: 'NEAREST', 'BILINEAR', 'BICUBIC', 'LANCZOS'. Default: 'BICUBIC'."] = "BICUBIC",  
    expandImage: Annotated[bool, "Expand image to fit rotated content. Default: false."] = False  
) -> dict:  
    """  
    Precise image rotation with advanced interpolation.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "rotate-precisely",  
        "params": {  
            "fileInput": fileInput,  
            "angle": angle,  
            "interpolationMethod": interpolationMethod,  
            "expandImage": expandImage,  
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