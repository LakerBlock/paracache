from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def denoise_audio(  
    fileInput: Annotated[List[str], "Input audio file to be denoised."],  
    noiseReductionLevel: Annotated[float, "Strength of noise reduction (0.0-1.0). Default: 0.5"],  
    preserveVoice: Annotated[bool, "Preserve voice frequencies during denoise. Default: true"],  
    outputFormat: Annotated[str, "Optional output audio format. Options: 'MP3', 'WAV', 'FLAC'. Default: 'WAV'"]  
) -> dict:  
    """  
    Reduce noise and enhance audio quality.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "denoise-audio",  
        "params": {  
            "fileInput": fileInput,  
            "noiseReductionLevel": noiseReductionLevel,  
            "preserveVoice": preserveVoice,  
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