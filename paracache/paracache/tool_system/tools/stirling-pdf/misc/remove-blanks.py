from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def remove_blanks(  
    fileInput: Annotated[List[str], "Input file name to be processed. This parameter is required."],  
    threshold: Annotated[int, "The threshold value to determine blank pages. Default value: example: 10."],  
    whitePercent: Annotated[float, "The percentage of white color on a page to consider it as blank. Default value: example: 99.9."]  
) -> dict:  
    """  
    This function removes blank pages from a PDF file based on specified thresholds for blankness.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "remove-blanks",  
        "params": {  
            "fileInput": fileInput,  
            "threshold": threshold,  
            "whitePercent": whitePercent,  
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