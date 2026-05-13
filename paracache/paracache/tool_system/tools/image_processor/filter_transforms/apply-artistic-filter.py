from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_artistic_filter(  
    fileInput: Annotated[List[str], "Input image for artistic filter, specified as filenames."],  
    filterType: Annotated[str, "Artistic filter style. Options: 'WATERCOLOR', 'PENCIL_SKETCH', 'COMIC_BOOK', 'MOSAIC', 'POINTILLISM', 'CUBIST', 'GLITCH'. Required."],  
    detailLevel: Annotated[str, "Artistic effect detail level. Options: 'LOW', 'MEDIUM', 'HIGH'. Default: 'MEDIUM'."] = "MEDIUM"  
) -> dict:  
    """  
    Apply artistic and creative filter effects to an input image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-artistic-filter",  
        "params": {  
            "fileInput": fileInput,  
            "filterType": filterType,  
            "detailLevel": detailLevel,  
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