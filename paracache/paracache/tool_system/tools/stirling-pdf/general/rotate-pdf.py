from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def rotate_pdf(  
    fileInput: Annotated[List[str], "Input file name to be processed. This parameter is required."],  
    angle: Annotated[int, "The angle by which to rotate the PDF file. This should be a multiple of 90. Default value: 90."]  
) -> dict:  
    """  
    Rotate a PDF file by a specified angle.  
    This function sends a request to rotate the provided PDF file based on the given angle.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "rotate-pdf",  
        "params": {  
            "fileInput": fileInput,  
            "angle": angle,  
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