from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def normalize_volume(  
    fileInput: Annotated[List[str], "Input audio file to normalize."],  
    targetLevel: Annotated[float, "Target dB level for normalization. Default: -3.0"],  
    normalizationType: Annotated[str, "Type of normalization. Options: 'PEAK', 'RMS', 'LUFS'. Default: 'LUFS'"]  
) -> dict:  
    """  
    Normalize audio volume to a standard level.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "normalize-volume",  
        "params": {  
            "fileInput": fileInput,  
            "targetLevel": targetLevel,  
            "normalizationType": normalizationType,  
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