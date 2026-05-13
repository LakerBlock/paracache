from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def resize_to_exact_dimensions(  
    fileInput: Annotated[List[str], "Input image file for exact resize. Required."],  
    width: Annotated[int, "Exact target width in pixels. Required."],  
    height: Annotated[int, "Exact target height in pixels. Required."],  
    fitMode: Annotated[str, "Strategy for fitting image to exact dimensions. Options: 'STRETCH', 'CROP_CENTER', 'CROP_TOP_LEFT', 'CROP_BOTTOM_RIGHT', 'LETTERBOX'. Default: 'STRETCH'."] = "STRETCH"  
) -> dict:  
    """  
    Resize an image to exact pixel dimensions.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "resize-to-exact-dimensions",  
        "params": {  
            "fileInput": fileInput,  
            "width": width,  
            "height": height,  
            "fitMode": fitMode,  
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