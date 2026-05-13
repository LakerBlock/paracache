from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def filter_page_count(  
    fileInput: Annotated[List[str], "Input file name to be processed. Required."],  
    comparator: Annotated[str, "The comparison type, accepts Greater, Equal, Less than. Allowed values: [ Greater, Equal, Less ]. Default: None."],  
    pageCount: Annotated[str, "Count. Default: None."]  
) -> dict:  
    """  
    Checks if a PDF is greater, less, or equal to a set page count.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "filter-page-count",  
        "params": {  
            "fileInput": fileInput,  
            "comparator": comparator,  
            "pageCount": pageCount,  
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