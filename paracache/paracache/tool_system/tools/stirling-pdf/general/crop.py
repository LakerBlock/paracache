from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def crop(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    x: Annotated[float, "The x-coordinate of the top-left corner of the crop area, default is 0."],  
    y: Annotated[float, "The y-coordinate of the top-left corner of the crop area, default is 0."],  
    width: Annotated[float, "The width of the crop area, default is the full width of the document."],  
    height: Annotated[float, "The height of the crop area, default is the full height of the document."]  
) -> dict:  
    """  
    Crops a PDF document based on the specified parameters.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "crop",  
        "params": {  
            "fileInput": fileInput,  
            "x": x,  
            "y": y,  
            "width": width,  
            "height": height,  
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