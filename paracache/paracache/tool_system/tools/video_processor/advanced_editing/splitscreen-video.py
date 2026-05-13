from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def splitscreen_video(  
    fileInputs: Annotated[List[str], "Input files to be operated."],  
    layout: Annotated[str, "Split-screen layout configuration. Options: 'HORIZONTAL_2', 'VERTICAL_2', 'QUAD'. Default: 'HORIZONTAL_2'."] = "HORIZONTAL_2",  
    borderWidth: Annotated[int, "Width of borders between videos in pixels. Default: 2."] = 2,  
    borderColor: Annotated[str, "Color of borders (hex code or color name). Default: 'black'."] = "black"  
) -> dict:  
    """  
    Create split-screen composition with multiple videos.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "splitscreen-video",  
        "params": {  
            "fileInput": fileInputs,  
            "layout": layout,  
            "borderWidth": borderWidth,  
            "borderColor": borderColor,  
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