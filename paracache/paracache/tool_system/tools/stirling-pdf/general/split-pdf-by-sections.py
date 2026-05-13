from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def split_pdf_by_sections(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    horizontalDivisions: Annotated[int, "Number of horizontal divisions for each PDF page. Default value: 2."],  
    verticalDivisions: Annotated[int, "Number of vertical divisions for each PDF page. Default value: 2."],  
    merge: Annotated[bool, "Merge the split documents into a single PDF. Default value: true."]  
) -> dict:  
    """  
    Splits PDF pages into smaller sections based on specified horizontal and vertical divisions,  
    with an option to merge the resulting sections into a single PDF.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "split-pdf-by-sections",  
        "params": {  
            "fileInput": fileInput,  
            "horizontalDivisions": horizontalDivisions,  
            "verticalDivisions": verticalDivisions,  
            "merge": merge,  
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