from langchain.tools import tool  
from typing import Annotated, List, Optional  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def scale_pages(  
    fileInput: Annotated[List[str], "Input file name to be processed. This parameter is required."],  
    pageSize: Annotated[str, "The scale of pages in the output PDF. Acceptable values are A0-A6, LETTER, LEGAL, KEEP. Default is None."],  
    scaleFactor: Annotated[float, "The scale of the content on the pages of the output PDF. Acceptable values are floats. Default is None."]  
) -> dict:  
    """  
    Change the size of a PDF page/document by scaling the pages and content.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "scale-pages",  
        "params": {  
            "fileInput": fileInput,  
            "pageSize": pageSize,  
            "scaleFactor": scaleFactor,  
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