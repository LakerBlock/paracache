from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def merge_audio_files(  
    fileInput: Annotated[List[str], "Input files to be operated."],  
    crossfadeDuration: Annotated[float, "Crossfade duration in seconds between files. Default: 0.0."],  
    outputFormat: Annotated[str, "Format of the merged output file. Options: 'MP3', 'WAV', 'FLAC'. Default: 'MP3'."]  
) -> dict:  
    """  
    Merge multiple audio files into one.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "merge-audio-files",  
        "params": {  
            "fileInput": fileInput,  
            "crossfadeDuration": crossfadeDuration,  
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