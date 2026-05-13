from langchain.tools import tool  
from typing import Annotated, List 
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def compress_pdf(  
    fileInput: Annotated[List[str], "Input file name to be processed. This parameter is required."],  
    optimizeLevel: Annotated[int, "The level of optimization to apply to the PDF file. Higher values indicate greater compression but may reduce quality. Allowed values: [1, 2, 3, 4, 5]. Default is None."],  
    expectedOutputSize: Annotated[str, "The expected output size, e.g. '100MB', '25KB', etc. Default is None."]  
) -> dict:  
    """  
    Optimize a PDF file by applying compression based on the specified optimization level and expected output size.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "compress-pdf",  
        "params": {  
            "fileInput": fileInput,  
            "optimizeLevel": optimizeLevel,  
            "expectedOutputSize": expectedOutputSize,  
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