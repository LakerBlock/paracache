from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def update_metadata(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    deleteAll: Annotated[bool, "Delete all metadata if set to true"],  
    author: Annotated[str, "The author of the document"],  
    creationDate: Annotated[str, "The creation date of the document (format: yyyy/MM/dd HH:mm:ss)"],  
    creator: Annotated[str, "The creator of the document"],  
    keywords: Annotated[str, "The keywords for the document"],  
    modificationDate: Annotated[str, "The modification date of the document (format: yyyy/MM/dd HH:mm:ss)"],  
    producer: Annotated[str, "The producer of the document"],  
    subject: Annotated[str, "The subject of the document"],  
    title: Annotated[str, "The title of the document"],  
    trapped: Annotated[str, "The trapped status of the document"],  
    allRequestParams: Annotated[dict, "Map list of key and value of custom parameters. Note these must start with customKey and customValue if they are non-standard"],  
) -> dict:  
    """  
    Update metadata of a PDF file.  
    This function allows you to update various metadata fields of a PDF document, including author, creation date, and more.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "update-metadata",  
        "params": {  
            "fileInput": fileInput,  
            "deleteAll": deleteAll,  
            "author": author,  
            "creationDate": creationDate,  
            "creator": creator,  
            "keywords": keywords,  
            "modificationDate": modificationDate,  
            "producer": producer,  
            "subject": subject,  
            "title": title,  
            "trapped": trapped,  
            "allRequestParams": allRequestParams,  
            FILE_KEY_NAME: "fileInput",  
        }  
    }  

    payload['params'] = {key: value for key, value in payload['params'].items() if value is not None}  
    
    try:  
        response = requests.post(USER_TOOL_URL, json=payload, timeout=timeout)  
 
        return response.json()  
    except requests.exceptions.RequestException as e:  
        return {"message": f"Request failed: {e}"}  
    except Exception as e:  
        return {"message": f"Unexpected error: {e}"}