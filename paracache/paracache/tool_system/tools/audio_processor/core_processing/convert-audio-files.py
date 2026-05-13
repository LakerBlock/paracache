from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def convert_audio_files(  
    fileInput: Annotated[List[str], "Input audio file to be converted."],  
    targetFormat: Annotated[str, "Target audio format for conversion. Options: 'MP3', 'WAV', 'FLAC'. Required."],  
    bitrate: Annotated[int, "Target bitrate in kbps for the converted audio. Default: 192."],  
    sampleRate: Annotated[int, "Target sample rate in Hz. Default: 44100."]  
) -> dict:  
    """  
    Convert audio files between different formats while preserving quality.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "convert-audio-files",  
        "params": {  
            "fileInput": fileInput,  
            "targetFormat": targetFormat,  
            "bitrate": bitrate,  
            "sampleRate": sampleRate,  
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