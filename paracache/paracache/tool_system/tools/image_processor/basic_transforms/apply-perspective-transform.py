from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_perspective_transform(  
    fileInput: Annotated[List[str], "Input image file for perspective transformation. Required."],  
    top_left_x: Annotated[float, "Top-left corner x coordinate. Required."],  
    top_left_y: Annotated[float, "Top-left corner y coordinate. Required."],  
    top_right_x: Annotated[float, "Top-right corner x coordinate. Required."],  
    top_right_y: Annotated[float, "Top-right corner y coordinate. Required."],  
    bottom_right_x: Annotated[float, "Bottom-right corner x coordinate. Required."],  
    bottom_right_y: Annotated[float, "Bottom-right corner y coordinate. Required."],  
    bottom_left_x: Annotated[float, "Bottom-left corner x coordinate. Required."],  
    bottom_left_y: Annotated[float, "Bottom-left corner y coordinate. Required."],  
    outputWidth: Annotated[int, "Output image width. Optional. Minimum: 1."],  
    outputHeight: Annotated[int, "Output image height. Optional. Minimum: 1."]  
) -> dict:  
    """  
    Applies an advanced perspective transformation to the input image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-perspective-transform",  
        "params": {  
            "fileInput": fileInput,  
            "top_left_x": top_left_x,  
            "top_left_y": top_left_y,  
            "top_right_x": top_right_x,  
            "top_right_y": top_right_y,  
            "bottom_right_x": bottom_right_x,  
            "bottom_right_y": bottom_right_y,  
            "bottom_left_x": bottom_left_x,  
            "bottom_left_y": bottom_left_y,  
            "outputWidth": outputWidth,  
            "outputHeight": outputHeight,  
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