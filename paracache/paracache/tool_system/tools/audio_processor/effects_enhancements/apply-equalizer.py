from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_equalizer(  
    fileInput: Annotated[List[str], "Input audio file for equalization."],  
    lowGain: Annotated[float, "Gain adjustment for low frequencies (in dB). Default: 0.0."],  
    midGain: Annotated[float, "Gain adjustment for mid frequencies (in dB). Default: 0.0."],  
    highGain: Annotated[float, "Gain adjustment for high frequencies (in dB). Default: 0.0."],  
    outputFormat: Annotated[str, "Optional output format after equalization. Options: 'MP3', 'WAV', 'FLAC'. Default: 'WAV'."]  
) -> dict:  
    """  
    Adjust frequency bands to equalize the audio.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-equalizer",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "lowGain": lowGain,  
            "midGain": midGain,  
            "highGain": highGain,  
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