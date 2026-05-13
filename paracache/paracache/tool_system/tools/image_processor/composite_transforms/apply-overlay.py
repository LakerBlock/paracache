from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_overlay(  
    baseImage: Annotated[List[str], "Background image for overlay."],  
    overlayImage: Annotated[List[str], "Watermark or overlay image."],  
    position: Annotated[str, "Predefined overlay positioning. Options: 'TOP_LEFT', 'TOP_RIGHT', 'BOTTOM_LEFT', 'BOTTOM_RIGHT', 'CENTER', 'CUSTOM'. Default: 'CENTER'."],  
    customX: Annotated[float, "Custom X coordinate for overlay positioning."],  
    customY: Annotated[float, "Custom Y coordinate for overlay positioning."]  
) -> dict:  
    """  
    Applies a watermark or overlay to a background image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-overlay",  
        "params": {  
            "baseImage": baseImage,  
            "overlayImage": overlayImage,  
            "position": position,  
            "customX": customX,  
            "customY": customY,  
            FILE_KEY_NAME: "baseImage",  
            "overlayImage": "overlayImage"  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}