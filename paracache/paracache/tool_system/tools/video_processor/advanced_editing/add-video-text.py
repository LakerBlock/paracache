from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def add_video_text(  
    fileInput: Annotated[List[str], "Input video file to process."],  
    text: Annotated[str, "Text content to display."],  
    startTime: Annotated[float, "Start time in seconds for text display. Default: 0.0."],  
    endTime: Annotated[float, "End time in seconds for text display (0 means end of video). Default: 0.0."],  
    fontName: Annotated[str, "Font to use for text. Default: 'Arial'."],  
    fontSize: Annotated[int, "Font size in points. Default: 32."],  
    textColor: Annotated[str, "Color of text (hex code or color name). Default: 'white'."],  
    position: Annotated[str, "Position of text overlay. Options: 'TOP', 'BOTTOM', 'CENTER', 'CUSTOM'. Default: 'BOTTOM'."]  
) -> dict:  
    """  
    Add text overlay or subtitles to a video.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "add-video-text",  
        "params": {  
            "fileInput": fileInput,  
            "text": text,  
            "startTime": startTime,  
            "endTime": endTime,  
            "fontName": fontName,  
            "fontSize": fontSize,  
            "textColor": textColor,  
            "position": position,  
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