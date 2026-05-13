from langchain.tools import tool  
from typing import Annotated, List, Optional  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def extract_image_scans(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    angleThreshold: Annotated[Optional[int], "The angle threshold for the image scan extraction. Default value: example: 5."],  
    tolerance: Annotated[Optional[int], "The tolerance for the image scan extraction. Default value: example: 20."],  
    minArea: Annotated[Optional[int], "The minimum area for the image scan extraction. Default value: example: 8000."],  
    minContourArea: Annotated[Optional[int], "The minimum contour area for the image scan extraction. Default value: example: 500."],  
    borderSize: Annotated[Optional[int], "The border size for the image scan extraction. Default value: example: 1."]  
) -> dict:  
    """  
    Extract image scans from an input file using specified parameters.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "extract-image-scans",  
        "params": {  
            "fileInput": fileInput,  
            "angleThreshold": angleThreshold,  
            "tolerance": tolerance,  
            "minArea": minArea,  
            "minContourArea": minContourArea,  
            "borderSize": borderSize,  
            FILE_KEY_NAME: "fileInput",  
        }  
    }  

    payload['params'] = {key: value for key, value in payload['params'].items() if value is not None}  
    
    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}