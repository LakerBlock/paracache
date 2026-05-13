from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def blend_images(  
    baseImage: Annotated[List[str], "Primary image for blending process, provided as a filename."],  
    overlayImage: Annotated[List[str], "Secondary image to blend with base, provided as a filename."],  
    blendMode: Annotated[str, "Image blending algorithm selection. Options: NORMAL, MULTIPLY, SCREEN, OVERLAY, DARKEN, LIGHTEN, COLOR_DODGE, COLOR_BURN, HARD_LIGHT, SOFT_LIGHT, DIFFERENCE, EXCLUSION. Default: 'NORMAL'."],  
    opacity: Annotated[float, "Overlay image transparency level, ranging from 0 to 1. Default: 0.5."]  
) -> dict:  
    """  
    Blend two images using advanced techniques and specified parameters.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "blend-images",  
        "params": {  
            "baseImage": baseImage,  
            "overlayImage": overlayImage,  
            "blendMode": blendMode,  
            "opacity": opacity,  
            FILE_KEY_NAME: "baseImage, overlayImage",  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}