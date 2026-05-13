from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def sanitize_pdf(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    removeJavaScript: Annotated[bool, "Remove JavaScript actions from the PDF. Default value: false."],  
    removeEmbeddedFiles: Annotated[bool, "Remove embedded files from the PDF. Default value: false."],  
    removeMetadata: Annotated[bool, "Remove metadata from the PDF. Default value: false."],  
    removeLinks: Annotated[bool, "Remove links from the PDF. Default value: false."],  
    removeFonts: Annotated[bool, "Remove fonts from the PDF. Default value: false."]  
) -> dict:  
    """  
    Sanitize a PDF file by removing specified elements such as JavaScript, embedded files, metadata, links, and fonts.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "sanitize-pdf",  
        "params": {  
            "fileInput": fileInput,  
            "removeJavaScript": removeJavaScript,  
            "removeEmbeddedFiles": removeEmbeddedFiles,  
            "removeMetadata": removeMetadata,  
            "removeLinks": removeLinks,  
            "removeFonts": removeFonts,  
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