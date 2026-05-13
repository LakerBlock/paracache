from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def remove_pages(  
    fileInput: Annotated[List[str], "Input file name to be processed. Required."],  
    pageNumbers: Annotated[str, "The pages to select. Supports ranges (e.g., '1,3,5-9'), 'all', or functions in the format 'an+b' where 'a' is the multiplier of the page number 'n', and 'b' is a constant (e.g., '2n+1', '3n', '6n-5'). Default is 'all'."]  
) -> dict:  
    """  
    Remove specified pages from a PDF file.  
    This function allows you to remove pages from a PDF by specifying the page numbers or ranges.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "remove-pages",  
        "params": {  
            "fileInput": fileInput,  
            "pageNumbers": pageNumbers,  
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