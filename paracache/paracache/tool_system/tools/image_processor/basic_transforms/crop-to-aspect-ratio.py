from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def crop_to_aspect_ratio(  
    fileInput: Annotated[List[str], "Input image file to be cropped."],  
    aspectRatio: Annotated[str, "Desired aspect ratio. Options: '1:1', '4:3', '16:9', '3:2', '2:3', '9:16'. Required."],  
    cropPosition: Annotated[str, "Position of crop area. Options: 'CENTER', 'TOP', 'BOTTOM', 'LEFT', 'RIGHT', 'TOP_LEFT', 'TOP_RIGHT', 'BOTTOM_LEFT', 'BOTTOM_RIGHT'. Default: 'CENTER'."] = "CENTER"  
) -> dict:  
    """  
    Crop an image to a specific aspect ratio.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "crop-to-aspect-ratio",  
        "params": {  
            "fileInput": fileInput,  
            "aspectRatio": aspectRatio,  
            "cropPosition": cropPosition,  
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