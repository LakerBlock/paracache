from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def shift_pitch(  
    fileInput: Annotated[List[str], "Input audio file for pitch shifting."],  
    semitones: Annotated[float, "Number of semitones to shift (positive for higher pitch, negative for lower)."],  
    outputFormat: Annotated[str, "Optional output format after pitch shifting. Default: 'WAV'. Options: 'MP3', 'WAV', 'FLAC'."] = "WAV"  
) -> dict:  
    """  
    Adjust the pitch of the audio file.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "shift-pitch",  
        "params": {  
            "fileInput": fileInput,  
            "semitones": semitones,  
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