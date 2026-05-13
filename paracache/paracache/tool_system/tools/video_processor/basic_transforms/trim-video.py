from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def trim_video(  
    fileInput: Annotated[List[str], "Input video file to trim."],  
    startTime: Annotated[float, "Start time in seconds."],  
    endTime: Annotated[float, "End time in seconds."],  
    preserveAudio: Annotated[bool, "Whether to preserve audio in trimmed segment. Default: true."],  
    outputFormat: Annotated[str, "Format of output video. Options: MP4, AVI, MOV, WEBM, MKV. Default: MP4."]  
) -> dict:  
    """  
    Cut out a segment of video between specified start and end times.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "trim-video",  
        "params": {  
            "fileInput": fileInput,  
            "startTime": startTime,  
            "endTime": endTime,  
            "preserveAudio": preserveAudio,  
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