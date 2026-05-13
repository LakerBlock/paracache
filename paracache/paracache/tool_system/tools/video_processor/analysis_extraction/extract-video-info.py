from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def extract_video_info(  
    fileInput: Annotated[List[str], "Input video file to analyze."],  
    includeStreams: Annotated[bool, "Include detailed stream information. Default: true."],  
    includeChapters: Annotated[bool, "Include chapter information if available. Default: true."]  
) -> dict:  
    """  
    Extract comprehensive metadata and technical information from video.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "extract-video-info",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "includeStreams": includeStreams,  
            "includeChapters": includeChapters  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}