from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def mirror_image(  
    fileInput: Annotated[List[str], "Input image file to be mirrored. Required."],  
    mirrorAxis: Annotated[str, "Axis of mirroring. Options: 'VERTICAL', 'HORIZONTAL', 'DIAGONAL_TOP_LEFT', 'DIAGONAL_TOP_RIGHT'. Required."]  
) -> dict:  
    """  
    Mirrors and reflects the input image based on the specified axis.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "mirror-image",  
        "params": {  
            "fileInput": fileInput,  
            "mirrorAxis": mirrorAxis,  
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