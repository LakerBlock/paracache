from langchain.tools import tool  
from typing import Annotated, List, Optional  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def update_exif_data(  
    fileInput: Annotated[List[str], "Input image to modify metadata, specified as filenames."],  
    artist: Annotated[Optional[str], "Artist name to add to EXIF metadata. Default: None."],  
    copyright: Annotated[Optional[str], "Copyright information to add to EXIF metadata. Default: None."],  
    dateTime: Annotated[Optional[str], "Date and time to add to EXIF metadata (format: YYYY:MM:DD HH:MM:SS). Default: None."],  
    imageDescription: Annotated[Optional[str], "Image description to add to EXIF metadata. Default: None."],  
    gpsLatitude: Annotated[Optional[float], "GPS latitude coordinates. Default: None."],  
    gpsLongitude: Annotated[Optional[float], "GPS longitude coordinates. Default: None."]  
) -> dict:  
    """  
    Modify or add EXIF metadata to an image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "update-exif-data",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "artist": artist,  
            "copyright": copyright,  
            "dateTime": dateTime,  
            "imageDescription": imageDescription,  
            "gpsLatitude": gpsLatitude,  
            "gpsLongitude": gpsLongitude  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}  
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}