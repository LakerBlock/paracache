from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def flatten(  
    fileInput: Annotated[List[str], "Input file name to be processed. Required."],  
    flattenOnlyForms: Annotated[bool, "True to flatten only the forms, false to flatten full PDF (Convert page to image). Default is false."]  
) -> dict:  
    """  
    Flattens PDF form fields or the full page based on the provided parameters.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "flatten",  
        "params": {  
            "fileInput": fileInput,  
            "flattenOnlyForms": flattenOnlyForms,  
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