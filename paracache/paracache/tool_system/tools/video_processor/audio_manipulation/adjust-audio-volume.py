from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def adjust_audio_volume(  
    fileInput: Annotated[List[str], "Input video file to process."],  
    volumeFactor: Annotated[float, "Volume multiplier (0.0-2.0, where 1.0 is original volume)."],  
    normalizeAudio: Annotated[bool, "Whether to normalize audio after adjustment. Default: false."]  
) -> dict:  
    """  
    Adjust audio volume in a video.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "adjust-audio-volume",  
        "params": {  
            "fileInput": fileInput,  
            "volumeFactor": volumeFactor,  
            "normalizeAudio": normalizeAudio,  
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