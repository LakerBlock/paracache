from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_classic_filter(  
    fileInput: Annotated[List[str], "Input image for filter application, specified as filenames."],  
    filterType: Annotated[str, "Classic filter style. Options: SEPIA, NOIR, VINTAGE, POLAROID, AGED_FILM, SOFT_FOCUS, CROSS_PROCESS."],  
    intensity: Annotated[float, "Filter effect strength, ranging from 0 to 1. Default: 0.7."]  
) -> dict:  
    """  
    Apply classic photographic filter effects to the input image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-classic-filter",  
        "params": {  
            "fileInput": fileInput,  
            "filterType": filterType,  
            "intensity": intensity,  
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