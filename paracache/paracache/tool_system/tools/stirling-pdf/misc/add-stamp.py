from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def add_stamp(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    pageNumbers: Annotated[str, "The pages to select, Supports ranges (e.g., '1,3,5-9'), or 'all' or functions in the format 'an+b' where 'a' is the multiplier of the page number 'n', and 'b' is a constant (e.g., '2n+1', '3n', '6n-5')"],  
    stampType: Annotated[str, "The stamp type (text or image). Allowed values: [ text, image ]."],  
    stampText: Annotated[str, "The stamp text"],  
    stampImage: Annotated[List[str], "Input image file for the stamp."],  
    alphabet: Annotated[str, "The selected alphabet. Allowed values: [ roman, arabic, japanese, korean, chinese ]. Default value: roman."],  
    fontSize: Annotated[float, "The font size of the stamp text. Default value: example: 30."],  
    rotation: Annotated[float, "The rotation of the stamp in degrees. Default value: example: 0."],  
    opacity: Annotated[float, "The opacity of the stamp (0.0 - 1.0). Default value: example: 0.5."],  
    position: Annotated[int, "Position for stamp placement based on a 1-9 grid (1: bottom-left, 2: bottom-center, ..., 9: top-right). Default value: example: 1."],  
    overrideX: Annotated[float, "Override X coordinate for stamp placement. If set, it will override the position-based calculation. Negative value means no override. Default value: example: -1."],  
    overrideY: Annotated[float, "Override Y coordinate for stamp placement. If set, it will override the position-based calculation. Negative value means no override. Default value: example: -1."],  
    customMargin: Annotated[str, "Specifies the margin size for the stamp. Allowed values: [ small, medium, large, x-large ]. Default value: medium."],  
    customColor: Annotated[str, "The color for stamp. Default value: #d3d3d3."]  
) -> dict:  
    """  
    Adds a stamp to a PDF file based on the provided parameters.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "add-stamp",  
        "params": {  
            "fileInput": fileInput,  
            "pageNumbers": pageNumbers,  
            "stampType": stampType,  
            "stampText": stampText,  
            "stampImage": stampImage,  
            "alphabet": alphabet,  
            "fontSize": fontSize,  
            "rotation": rotation,  
            "opacity": opacity,  
            "position": position,  
            "overrideX": overrideX,  
            "overrideY": overrideY,  
            "customMargin": customMargin,  
            "customColor": customColor,  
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