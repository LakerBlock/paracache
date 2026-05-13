from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def fade_audio(  
    fileInput: Annotated[List[str], "Input video file to process."],  
    fadeInDuration: Annotated[float, "Duration of audio fade-in in seconds. Default: 2.0"],  
    fadeOutDuration: Annotated[float, "Duration of audio fade-out in seconds. Default: 2.0"],  
    fadeType: Annotated[str, "Type of fade curve to apply. Options: 'LINEAR', 'EXPONENTIAL', 'LOGARITHMIC'. Default: 'LINEAR'"],  
) -> dict:  
    """  
    Add fade-in and fade-out effects to video audio.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "fade-audio",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "fadeInDuration": fadeInDuration,  
            "fadeOutDuration": fadeOutDuration,  
            "fadeType": fadeType,  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}