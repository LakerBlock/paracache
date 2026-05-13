from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def edit_metadata(  
    fileInput: Annotated[List[str], "Input audio file to edit metadata."],  
    title: Annotated[str, "Title of the track."],  
    artist: Annotated[str, "Artist name."],  
    album: Annotated[str, "Album name."],  
    year: Annotated[str, "Release year."]  
) -> dict:  
    """  
    Edit metadata of an audio file.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "edit-metadata",  
        "params": {  
            "fileInput": fileInput,  
            FILE_KEY_NAME: "fileInput",  
            "title": title,  
            "artist": artist,  
            "album": album,  
            "year": year  
        }  
    }  

    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}   
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}