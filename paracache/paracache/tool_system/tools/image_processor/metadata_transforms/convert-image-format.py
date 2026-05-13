from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def convert_image_format(  
    fileInput: Annotated[List[str], "Input image to convert, specified as filenames."],  
    targetFormat: Annotated[str, "Target image format. Options: 'JPEG', 'PNG', 'WEBP', 'TIFF', 'BMP', 'AVIF'. Required."],  
    metadataHandling: Annotated[str, "How to handle metadata during conversion. Options: 'PRESERVE', 'STRIP', 'MINIMAL'. Default: 'PRESERVE'."] = "PRESERVE"  
) -> dict:  
    """  
    Convert image format with metadata preservation.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "convert-image-format",  
        "params": {  
            "fileInput": fileInput,  
            "targetFormat": targetFormat,  
            "metadataHandling": metadataHandling,  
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