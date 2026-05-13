from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def split_by_size_or_count(  
    fileInput: Annotated[List[str], "Input file name to be processed. This parameter is required."],
    splitType: Annotated[int, "Determines the type of split: 0 for size, 1 for page count, 2 for document count. Default value: 0."], 
    splitValue: Annotated[str, "Value for split: size in MB (e.g., '10MB') or number of pages (e.g., '5'). Default value: 10MB."]  
) -> dict:  
    """  
    Auto split PDF pages into separate documents based on size or count.  
    This function allows you to specify how to split the PDF files, either by size, page count, or document count.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "split-by-size-or-count",  
        "params": {  
            "fileInput": fileInput,  
            "splitType": splitType,  
            "splitValue": splitValue,  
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