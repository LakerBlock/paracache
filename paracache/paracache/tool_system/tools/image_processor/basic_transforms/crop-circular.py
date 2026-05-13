from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def crop_circular(  
    fileInput: Annotated[List[str], "Input image file for circular crop. Required."],  
    diameter: Annotated[int, "Diameter of circular crop. Required. Minimum: 1."],  
    cropPosition: Annotated[str, "Position of circular crop. Default: 'CENTER'. Options: 'CENTER', 'TOP', 'BOTTOM', 'LEFT', 'RIGHT'."],  
    backgroundColor: Annotated[str, "Background color for circular crop. Default: 'transparent'."]  
) -> dict:  
    """  
    Perform circular or elliptical cropping on an image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "crop-circular",  
        "params": {  
            "fileInput": fileInput,  
            "diameter": diameter,  
            "cropPosition": cropPosition,  
            "backgroundColor": backgroundColor,  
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