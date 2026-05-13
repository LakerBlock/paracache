from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def extract_audio_track(  
    fileInput: Annotated[List[str], "Input video file to extract audio from."],  
    audioFormat: Annotated[str, "Output audio format. Options: 'MP3', 'WAV', 'FLAC'. Default: 'MP3'."] = "MP3",  
    audioBitrate: Annotated[int, "Audio bitrate in kbps. Default: 192."] = 192  
) -> dict:  
    """  
    Extract audio from a video file.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "extract-audio-track",  
        "params": {  
            "fileInput": fileInput,  
            "audioFormat": audioFormat,  
            "audioBitrate": audioBitrate,  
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