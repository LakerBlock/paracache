from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def multi_page_layout(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    pagesPerSheet: Annotated[int, "The number of pages to fit onto a single sheet in the output PDF. Allowed values: [2, 3, 4, 9, 16]."],  
    addBorder: Annotated[bool, "Boolean for if you wish to add border around the pages. Default is False."] = False  
) -> dict:  
    """  
    Merges multiple pages of a PDF document into a single page.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "multi-page-layout",  
        "params": {  
            "fileInput": fileInput,  
            "pagesPerSheet": pagesPerSheet,  
            "addBorder": addBorder,  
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