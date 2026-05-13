from langchain.tools import tool  
from typing import Annotated, List, Optional  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def auto_redact(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    listOfText: Annotated[str, "List of text to redact from the PDF"],  
    useRegex: Annotated[bool, "Whether to use regex for the listOfText. Default value: false."],  
    wholeWordSearch: Annotated[bool, "Whether to use whole word search. Default value: false."],  
    redactColor: Annotated[str, "The color for redaction. Default value: #000000."] ,  
    customPadding: Annotated[int, "Custom padding for redaction"],  
    convertPDFToImage: Annotated[bool, "Convert the redacted PDF to an image. Default value: false."]  
) -> dict:  
    """  
    Redacts specified text from a PDF document and optionally converts it to an image.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "auto-redact",  
        "params": {  
            "fileInput": fileInput,  
            "listOfText": listOfText,  
            "useRegex": useRegex,  
            "wholeWordSearch": wholeWordSearch,  
            "redactColor": redactColor,  
            "customPadding": customPadding,  
            "convertPDFToImage": convertPDFToImage,  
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