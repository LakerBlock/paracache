
from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def remove_silence(  
    fileInput: Annotated[List[str], "Input audio file for silence removal."],  
    silenceThreshold: Annotated[float, "Volume threshold in dB for silence. Default: -40.0"],  
    minSilenceDuration: Annotated[float, "Minimum duration in seconds to treat as silence. Default: 0.5"],  
    outputFormat: Annotated[str, "Optional output format after silence removal. Options: 'MP3', 'WAV', 'FLAC'. Default: 'WAV'"]  
) -> dict:  
    """  
    Remove silent segments from an audio file.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "remove-silence",  
        "params": {  
            "fileInput": fileInput,  
            "silenceThreshold": silenceThreshold,  
            "minSilenceDuration": minSilenceDuration,  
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