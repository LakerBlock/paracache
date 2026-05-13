
from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def merge_multiple_images(  
    images: Annotated[List[str], "Collection of images for merging. Minimum: 2, Maximum: 10."],  
    mergeMode: Annotated[str, "Image merging configuration. Options: 'HORIZONTAL', 'VERTICAL', 'GRID', 'STACK'. Default: 'HORIZONTAL'."] = "HORIZONTAL",  
    spacing: Annotated[int, "Interval between merged images. Minimum: 0, Maximum: 100. Default: 0."] = 0  
) -> dict:  
    """  
    Merges multiple images using specified composition techniques.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "merge-multiple-images",  
        "params": {  
            "images": images,  
            "mergeMode": mergeMode,  
            "spacing": spacing,  
            FILE_KEY_NAME: "images",  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}  
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}