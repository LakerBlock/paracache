from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def merge_pdfs(  
    fileInput: Annotated[List[str], "Input PDF files to be processed."],  
    sortType: Annotated[str, "The type of sorting to be applied on the input files before merging. Allowed values: [orderProvided, byFileName, byDateModified, byDateCreated, byPDFTitle]. Default value: orderProvided."],  
    removeCertSign: Annotated[bool, "Indicates whether to remove certificate signatures."]  
) -> dict:  
    """  
    Merges multiple PDF files into one, with optional sorting and certificate signature removal.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "merge-pdfs",  
        "params": {  
            "fileInput": fileInput,  
            "sortType": sortType,  
            "removeCertSign": removeCertSign,  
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