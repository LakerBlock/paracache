from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def optimize_video_streaming(  
    fileInput: Annotated[List[str], "Input file to be operated."],  
    targetPlatform: Annotated[str, "Target streaming platform. Options: WEB, YOUTUBE, FACEBOOK, INSTAGRAM, TWITTER. Default: 'WEB'."] = "WEB",  
    qualityLevel: Annotated[str, "Quality level for streaming. Options: SD, HD, FULL_HD, ULTRA_HD. Default: 'HD'."] = "HD",  
    enableFastStart: Annotated[bool, "Optimize for fast playback start. Default: true."] = True  
) -> dict:  
    """  
    Optimize video for web streaming.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "optimize-video-streaming",  
        "params": {  
            "fileInput": fileInput,  
            "targetPlatform": targetPlatform,  
            "qualityLevel": qualityLevel,  
            "enableFastStart": enableFastStart,  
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