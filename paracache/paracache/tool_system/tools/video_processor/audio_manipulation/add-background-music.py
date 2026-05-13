from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def add_background_music(  
    videoInput: Annotated[List[str], "Input video file to process."],  
    musicInput: Annotated[List[str], "Music file to add as background."],  
    musicVolume: Annotated[float, "Volume of background music (0.0-1.0). Default: 0.3."],  
    originalAudioVolume: Annotated[float, "Volume of original audio (0.0-1.0). Default: 1.0."],  
    loopMusic: Annotated[bool, "Whether to loop music if shorter than video. Default: true."]  
) -> dict:  
    """  
    Add background music to a video with volume control.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "add-background-music",  
        "params": {  
            "videoInput": videoInput,  
            "musicInput": musicInput,  
            "musicVolume": musicVolume,  
            "originalAudioVolume": originalAudioVolume,  
            "loopMusic": loopMusic,  
            FILE_KEY_NAME: "videoInput",  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}