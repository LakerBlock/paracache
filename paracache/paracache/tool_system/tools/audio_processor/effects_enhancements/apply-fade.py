from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout 
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_fade(  
    fileInput: Annotated[List[str], "Input audio file for fade effects."],  
    fadeInDuration: Annotated[float, "Fade in duration in seconds. Default: 0.0."],  
    fadeOutDuration: Annotated[float, "Fade out duration in seconds. Default: 0.0."],  
    outputFormat: Annotated[str, "Optional output format after fade effects. Options: 'MP3', 'WAV', 'FLAC'. Default: 'WAV'."]  
) -> dict:  
    """  
    Apply fade in and fade out effects to the audio.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
    payload = {  
        "uid": uid,  
        "tool_name": "apply-fade",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "fadeInDuration": fadeInDuration,  
            "fadeOutDuration": fadeOutDuration,  
            "outputFormat": outputFormat  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}