from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def optimize_compression(  
    fileInput: Annotated[List[str], "Input audio file to compress."],  
    qualityLevel: Annotated[float, "Quality level (0.0-1.0, where 1.0 is highest). Default: 0.7."],  
    targetSizeMB: Annotated[float, "Approximate target file size in MB. Default: 0."],  
    outputFormat: Annotated[str, "Format for the compressed output. Default: 'MP3'."]  
) -> dict:  
    """  
    Optimize audio compression ratio while maintaining quality.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "optimize-compression",  
        "params": {  
            "fileInput": fileInput,  
            "qualityLevel": qualityLevel,  
            "targetSizeMB": targetSizeMB,  
            "outputFormat": outputFormat,  
            FILE_KEY_NAME: "fileInput",  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}