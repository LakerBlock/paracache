from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def convert_video_files(  
    fileInput: Annotated[List[str], "Input file to be operated."],  
    targetFormat: Annotated[str, "Target video format for conversion. Options: MP4, AVI, MOV, MKV, FLV."],  
    codec: Annotated[str, "Video codec to use for encoding. Options: H264, H265, VP9, MPEG4. Default: H264."],  
    bitrate: Annotated[int, "Target bitrate in kbps. Default: 2000."],  
    preserveAudio: Annotated[bool, "Whether to preserve audio in output video. Default: true."]  
) -> dict:  
    """  
    Convert video between different formats while preserving quality.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "convert-video-files",  
        "params": {  
            "fileInput": fileInput,  
            "targetFormat": targetFormat,  
            "codec": codec,  
            "bitrate": bitrate,  
            "preserveAudio": preserveAudio,  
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