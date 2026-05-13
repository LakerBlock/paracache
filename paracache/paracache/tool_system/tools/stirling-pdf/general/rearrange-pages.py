from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def rearrange_pages(  
    fileInput: Annotated[List[str], "Input file name to be processed. Required."],  
    pageNumbers: Annotated[str, "The pages to select. Supports ranges (e.g., '1,3,5-9'), 'all', or functions in the format 'an+b'. Default: None."],  
    customMode: Annotated[str, "The custom mode for page rearrangement. Valid values: REVERSE_ORDER, DUPLEX_SORT, BOOKLET_SORT, ODD_EVEN_SPLIT, ODD_EVEN_MERGE, REMOVE_FIRST, REMOVE_LAST, REMOVE_FIRST_AND_LAST. Default: None."]  
) -> dict:  
    """  
    Rearranges pages in a PDF file based on specified parameters.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "rearrange-pages",  
        "params": {  
            "fileInput": fileInput,  
            "pageNumbers": pageNumbers,  
            "customMode": customMode,  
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