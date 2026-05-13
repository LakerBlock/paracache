from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def extract_exif_data(  
    fileInput: Annotated[List[str], "Input image for EXIF metadata extraction, specified as filenames."],  
    detailLevel: Annotated[str, "Depth of metadata extraction. Options: 'BASIC', 'STANDARD', 'COMPREHENSIVE'. Default: 'STANDARD'."] = "STANDARD"  
) -> dict:  
    """  
    Extracts detailed EXIF metadata from the provided image files.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "extract-exif-data",  
        "params": {  
            "fileInput": fileInput,  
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