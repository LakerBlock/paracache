from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def convert_channels(  
    fileInput: Annotated[List[str], "Input audio file for channel conversion."],  
    targetChannels: Annotated[str, "Desired channel configuration. Options: 'MONO', 'STEREO'. Required."],  
    mixingMethod: Annotated[str, "Method for converting stereo to mono. Options: 'AVERAGE', 'LEFT_ONLY', 'RIGHT_ONLY'. Default: 'AVERAGE'."]  
) -> dict:  
    """  
    Convert audio between mono and stereo.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "convert-channels",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "targetChannels": targetChannels,  
            "mixingMethod": mixingMethod,  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}