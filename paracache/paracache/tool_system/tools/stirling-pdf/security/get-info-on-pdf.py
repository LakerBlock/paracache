from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def get_info_on_pdf(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    parameter1: Annotated[int, "parameter1 for api"],  
) -> dict:  
    """  
    This function sends a POST request to the API to retrieve information on a PDF file.  
    It requires a file input and an additional parameter for processing.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "get-info-on-pdf",  
        "params": {  
            "fileInput": fileInput,  
            "parameter1": parameter1,  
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