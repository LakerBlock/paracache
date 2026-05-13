from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def chromakey_basic(  
    fileInput: Annotated[List[str], "Input video file with green/blue screen."],  
    keyColor: Annotated[str, "Color to key out (hex code or color name). Default: '#00FF00'."] = "#00FF00",  
    similarity: Annotated[float, "Color similarity threshold (0.0-1.0). Default: 0.4."] = 0.4,  
    backgroundImage: Annotated[List[str], "Optional background image to replace keyed color."] = None  
) -> dict:  
    """  
    Apply basic chroma key (green/blue screen) effect to video.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "chromakey-basic",  
        "params": {  
            "fileInput": fileInput,  
            "keyColor": keyColor,  
            "similarity": similarity,  
            "backgroundImage": backgroundImage,  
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