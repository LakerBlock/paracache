from langchain.tools import tool  
from typing import Annotated, List
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def extract_images(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    format: Annotated[str, "The output image format e.g., 'png', 'jpeg', or 'gif'. Allowed values: [ png, jpeg, gif ]."],  
    allowDuplicates: Annotated[bool, "Boolean to enable/disable the saving of duplicate images, true to enable duplicates. Default is false."]  
) -> dict:  
    """  
    Extract images from a PDF file and return the results.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "extract-images",  
        "params": {  
            "fileInput": fileInput,  
            "format": format,  
            "allowDuplicates": allowDuplicates,  
            FILE_KEY_NAME: "fileInput",  
        }  
    }  

    payload['params'] = {key: value for key, value in payload['params'].items() if value is not None}  
    
    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}