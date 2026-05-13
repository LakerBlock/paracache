from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def add_watermark(  
    fileInput: Annotated[List[str], "Input file to be operated."],  
    watermarkType: Annotated[str, "Type of watermark. Options: TEXT, IMAGE, COPYRIGHT, DIGITAL_SIGNATURE."],  
    watermarkText: Annotated[str, "Text to use in the watermark."],  
    fontFamily: Annotated[str, "Font family for text watermark. Default: 'Arial'."],  
    fontSize: Annotated[int, "Font size for text watermark. Default: 36."],  
    watermarkColor: Annotated[str, "Color for the watermark (hex format). Default: '#FFFFFF'."],  
    opacity: Annotated[float, "Opacity level for watermark (0.0-1.0). Default: 0.7."],  
    placement: Annotated[str, "Watermark positioning. Options: TOP_LEFT, TOP_RIGHT, BOTTOM_LEFT, BOTTOM_RIGHT, CENTER. Default: 'BOTTOM_RIGHT'."]  
) -> dict:  
    """  
    Adds a digital watermark to an image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "add-watermark",  
        "params": {  
            "fileInput": fileInput,  
            "watermarkType": watermarkType,  
            "watermarkText": watermarkText,  
            "fontFamily": fontFamily,  
            "fontSize": fontSize,  
            "watermarkColor": watermarkColor,  
            "opacity": opacity,  
            "placement": placement,  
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