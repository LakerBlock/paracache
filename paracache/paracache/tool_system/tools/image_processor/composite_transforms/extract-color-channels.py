from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def extract_color_channels(  
    fileInput: Annotated[List[str], "Source image for channel decomposition, provided as filenames."],  
    channelMode: Annotated[str, "Channel separation methodology. Options: 'RGB', 'RGBA', 'HSV', 'CMYK'. Default: 'RGB'."] = "RGB"  
) -> dict:  
    """  
    Extracts detailed color channels from the provided image file(s).  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "extract-color-channels",  
        "params": {  
            "fileInput": fileInput,  
            "channelMode": channelMode,  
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