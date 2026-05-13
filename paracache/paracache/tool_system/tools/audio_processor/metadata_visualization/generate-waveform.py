
from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def generate_waveform(  
    fileInput: Annotated[List[str], "Input audio file to generate waveform."],  
    width: Annotated[int, "Width of the waveform image in pixels. Default: 800."],  
    height: Annotated[int, "Height of the waveform image in pixels. Default: 400."],  
    color: Annotated[str, "Color of the waveform. Default: 'blue'."]  
) -> dict:  
    """  
    Generate a waveform image of the audio file.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "generate-waveform",  
        "params": {  
            "fileInput": fileInput,  
            "width": width,  
            "height": height,  
            "color": color,  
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