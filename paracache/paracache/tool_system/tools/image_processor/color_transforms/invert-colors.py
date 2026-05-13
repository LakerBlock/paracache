from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def invert_colors(  
    fileInput: Annotated[List[str], "Input image for color inversion, specified as filenames."],  
    channelMode: Annotated[str, "Color channel inversion strategy. Options: 'RGB', 'GRAYSCALE', 'INDIVIDUAL_CHANNELS'. Default: 'RGB'."] = "RGB"  
) -> dict:  
    """  
    Inverts the colors of the provided image using the specified channel mode.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "invert-colors",  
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