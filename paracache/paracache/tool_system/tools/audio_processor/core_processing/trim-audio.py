from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def trim_audio(  
    fileInput: Annotated[List[str], "Input audio file to trim."],  
    startTime: Annotated[float, "Start time in seconds."],  
    endTime: Annotated[float, "End time in seconds."],  
    fadeIn: Annotated[float, "Fade in duration in seconds. Default: 0.0."],  
    fadeOut: Annotated[float, "Fade out duration in seconds. Default: 0.0."]  
) -> dict:  
    """  
    Trim audio to extract a specific section.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "trim-audio",  
        "params": {  
            "fileInput": fileInput,  
            "startTime": startTime,  
            "endTime": endTime,  
            "fadeIn": fadeIn,  
            "fadeOut": fadeOut,  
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