from langchain.tools import tool  
from typing import Annotated, List, Optional  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def add_page_numbers(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    pageNumbers: Annotated[Optional[str], "The pages to select, Supports ranges (e.g., '1,3,5-9'), or 'all' or functions in the format 'an+b' where 'a' is the multiplier of the page number 'n', and 'b' is a constant (e.g., '2n+1', '3n', '6n-5')."],  
    customMargin: Annotated[Optional[str], "Custom margin: small/medium/large. Allowed values: [small, medium, large]."],  
    fontSize: Annotated[Optional[float], "Font size."],  
    fontType: Annotated[Optional[str], "Font type."],  
    position: Annotated[Optional[int], "Position: 1 of 9 positions. Default value: maximum: 9."],  
    startingNumber: Annotated[Optional[int], "Starting number. Default value: minimum: 1."],  
    pagesToNumber: Annotated[Optional[str], "Which pages to number, default all."],  
    customText: Annotated[Optional[str], "Custom text: defaults to just number but can have things like 'Page {n} of {p}'."]  
) -> dict:  
    """  
    Adds page numbers to a PDF document based on the provided parameters.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "add-page-numbers",  
        "params": {  
            "fileInput": fileInput,  
            "pageNumbers": pageNumbers,  
            "customMargin": customMargin,  
            "fontSize": fontSize,  
            "fontType": fontType,  
            "position": position,  
            "startingNumber": startingNumber,  
            "pagesToNumber": pagesToNumber,  
            "customText": customText,  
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