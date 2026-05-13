from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def add_video_watermark(  
    fileInput: Annotated[List[str], "Input video file to watermark."],  
    watermarkType: Annotated[str, "Type of watermark to add. Must be either 'IMAGE' or 'TEXT'."],  
    watermarkImage: Annotated[List[str], "Image file to use as watermark (required if type is IMAGE)."],  
    watermarkText: Annotated[List[str], "Text to use as watermark (required if type is TEXT)."],  
    position: Annotated[str, "Position of watermark. Options: 'TOP_LEFT', 'TOP_RIGHT', 'BOTTOM_LEFT', 'BOTTOM_RIGHT', 'CENTER'. Default: 'BOTTOM_RIGHT'."],  
    opacity: Annotated[float, "Opacity of watermark (0.0-1.0). Default: 0.7."]  
) -> dict:  
    """  
    Add watermark image or text to video.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "add-video-watermark",  
        "params": {  
            "fileInput": fileInput,  
            "watermarkType": watermarkType,  
            "watermarkImage": watermarkImage,  
            "watermarkText": watermarkText,  
            "position": position,  
            "opacity": opacity,  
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