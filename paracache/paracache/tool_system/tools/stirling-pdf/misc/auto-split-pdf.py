from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def auto_split_pdf(  
    fileInput: Annotated[List[str], "Input file name to be processed. This parameter is required."],  
    duplexMode: Annotated[bool, "Flag indicating if the duplex mode is active, where the page after the divider also gets removed. Default value: false."] = False  
) -> dict:  
    """  
    Automatically splits PDF pages into separate documents based on the provided input file.  
    The duplex mode can be activated to remove the page following the divider as well.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "auto-split-pdf",  
        "params": {  
            "fileInput": fileInput,  
            "duplexMode": duplexMode,  
            FILE_KEY_NAME: "fileInput",  
        }  
    }  

    payload['params'] = {key: value for key, value in payload['params'].items() if value}  
    
    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}