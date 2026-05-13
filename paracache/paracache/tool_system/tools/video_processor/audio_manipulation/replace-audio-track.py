from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def replace_audio_track(  
    videoInput: Annotated[List[str], "Input video file to modify."],  
    audioInput: Annotated[List[str], "Audio file to use as new soundtrack."],  
    mixAudio: Annotated[bool, "Whether to mix with existing audio or completely replace it. Default: false."],  
    audioVolume: Annotated[float, "Volume adjustment factor for new audio (0.0-2.0). Default: 1.0."],  
    outputFormat: Annotated[str, "Format of output video. Options: MP4, AVI, MOV, WEBM, MKV. Default: MP4."]  
) -> dict:  
    """  
    Replace audio track in video with a new audio file.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "replace-audio-track",  
        "params": {  
            "videoInput": videoInput,  
            "audioInput": audioInput,  
            "mixAudio": mixAudio,  
            "audioVolume": audioVolume,  
            "outputFormat": outputFormat,  
            FILE_KEY_NAME: "audioInput",  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}