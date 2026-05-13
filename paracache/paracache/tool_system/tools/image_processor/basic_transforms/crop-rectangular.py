from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def crop_rectangular(  
    fileInput: Annotated[List[str], "Input image file to be cropped."],  
    x: Annotated[int, "X-coordinate of the crop start point. Must be 0 or greater."],  
    y: Annotated[int, "Y-coordinate of the crop start point. Must be 0 or greater."],  
    width: Annotated[int, "Width of the crop area. Must be at least 1."],  
    height: Annotated[int, "Height of the crop area. Must be at least 1."]  
) -> dict:  
    """  
    Standard rectangular image cropping.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "crop-rectangular",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "x": x,  
            "y": y,  
            "width": width,  
            "height": height  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}