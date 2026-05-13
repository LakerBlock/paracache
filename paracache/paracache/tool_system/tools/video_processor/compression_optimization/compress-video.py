from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def compress_video(  
    fileInput: Annotated[List[str], "Input video file to compress."],  
    targetSize: Annotated[int, "Target file size in MB (0 for auto). Default: 0."],  
    compressionLevel: Annotated[str, "Compression quality level. Options: LOW, MEDIUM, HIGH, VERY_HIGH. Default: MEDIUM."],  
    reduceResolution: Annotated[bool, "Allow reducing resolution to achieve compression. Default: true."],  
    outputFormat: Annotated[str, "Format of compressed video. Options: MP4, WEBM, MKV. Default: MP4."]  
) -> dict:  
    """  
    Compress video file while balancing quality and size.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "compress-video",  
        "params": {  
            "fileInput": fileInput,  
            "targetSize": targetSize,  
            "compressionLevel": compressionLevel,  
            "reduceResolution": reduceResolution,  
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