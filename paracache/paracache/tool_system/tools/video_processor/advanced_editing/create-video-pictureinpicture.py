from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def create_video_pictureinpicture(  
    mainVideo: Annotated[List[str], "Main (background) video file."],  
    pipVideo: Annotated[List[str], "Picture-in-picture (overlay) video file."],  
    pipPosition: Annotated[str, "Position of the PiP video. Options: TOP_LEFT, TOP_RIGHT, BOTTOM_LEFT, BOTTOM_RIGHT, CENTER. Default: BOTTOM_RIGHT."],  
    pipSize: Annotated[float, "Size of PiP as fraction of main video (0.1-0.5). Default: 0.25."],  
    startTime: Annotated[float, "Start time in seconds for PiP effect. Default: 0.0."],  
    endTime: Annotated[float, "End time in seconds for PiP effect (0 means end of video). Default: 0.0."]  
) -> dict:  
    """  
    Create picture-in-picture effect with two videos.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "create-video-pictureinpicture",  
        "params": {  
            "fileInput": mainVideo[0],  
            "pipInput": pipVideo[0],  
            "pipPosition": pipPosition,  
            "pipSize": pipSize,  
            "startTime": startTime,  
            "endTime": endTime,  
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