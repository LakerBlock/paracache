from langchain.tools import tool  
from typing import Annotated, List, Optional  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def add_password(  
    fileInput: Annotated[List[str], "Input file name to be processed."],  
    ownerPassword: Annotated[Optional[str], "The owner password to be added to the PDF file (Restricts what can be done with the document once it is opened)."],  
    password: Annotated[Optional[str], "The password to be added to the PDF file (Restricts the opening of the document itself)."],  
    keyLength: Annotated[Optional[int], "The length of the encryption key. Allowed values: [40, 128, 256]. Default value: 256."],  
    canAssembleDocument: Annotated[Optional[bool], "Whether the document assembly is allowed. Default value: false."],  
    canExtractContent: Annotated[Optional[bool], "Whether content extraction for accessibility is allowed. Default value: false."],  
    canExtractForAccessibility: Annotated[Optional[bool], "Whether content extraction for accessibility is allowed. Default value: false."],  
    canFillInForm: Annotated[Optional[bool], "Whether form filling is allowed. Default value: false."],  
    canModify: Annotated[Optional[bool], "Whether the document modification is allowed. Default value: false."],  
    canModifyAnnotations: Annotated[Optional[bool], "Whether modification of annotations is allowed. Default value: false."],  
    canPrint: Annotated[Optional[bool], "Whether printing of the document is allowed. Default value: false."],  
    canPrintFaithful: Annotated[Optional[bool], "Whether faithful printing is allowed. Default value: false."]  
) -> dict:  
    """  
    Adds a password to a PDF file, allowing for various permissions and restrictions.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "add-password",  
        "params": {  
            "fileInput": fileInput,  
            "ownerPassword": ownerPassword,  
            "password": password,  
            "keyLength": keyLength,  
            "canAssembleDocument": canAssembleDocument,  
            "canExtractContent": canExtractContent,  
            "canExtractForAccessibility": canExtractForAccessibility,  
            "canFillInForm": canFillInForm,  
            "canModify": canModify,  
            "canModifyAnnotations": canModifyAnnotations,  
            "canPrint": canPrint,  
            "canPrintFaithful": canPrintFaithful,  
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