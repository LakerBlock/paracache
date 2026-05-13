from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def change_tempo(  
    fileInput: Annotated[List[str], "Input audio file for tempo adjustment."],  
    tempoFactor: Annotated[float, "Factor to adjust tempo (e.g., 1.2 for 20% faster)."],  
    outputFormat: Annotated[str, "Optional output format after tempo change. Options: 'MP3', 'WAV', 'FLAC'. Default: 'WAV'."] = "WAV"  
) -> dict:  
    """  
    Change the tempo of the audio without altering the pitch.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "change-tempo",  
        "params": {  
            "fileInput": fileInput,  
            "tempoFactor": tempoFactor,  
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