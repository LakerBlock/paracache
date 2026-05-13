from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_reverb(  
    fileInput: Annotated[List[str], "Input file to be operated."],  
    reverbLevel: Annotated[float, "Intensity of reverb (0.0-1.0). Default: 0.5."],  
    outputFormat: Annotated[str, "Optional output format after applying reverb. Options: 'MP3', 'WAV', 'FLAC'. Default: 'WAV'."]  
) -> dict:  
    """  
    Apply reverb effect to the audio.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-reverb",  
        "params": {  
            "fileInput": fileInput,  
            "reverbLevel": reverbLevel,  
            "outputFormat": outputFormat,  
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