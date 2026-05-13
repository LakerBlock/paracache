from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def add_image(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    imageFile: Annotated[List[str], "Image file to overlay on the PDF."],  
    x: Annotated[float, "The x-coordinate at which to place the top-left corner of the image. Default value: 0."],  
    y: Annotated[float, "The y-coordinate at which to place the top-left corner of the image. Default value: 0."],  
    everyPage: Annotated[bool, "Whether to overlay the image onto every page of the PDF. Default value: false."]  
) -> dict:  
    """  
    Overlay an image onto a PDF file at specified coordinates.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "add-image",  
        "params": {  
            "fileInput": fileInput,  
            "imageFile": imageFile,  
            "x": x,  
            "y": y,  
            "everyPage": everyPage,  
            FILE_KEY_NAME: ["fileInput", "imageFile"],  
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