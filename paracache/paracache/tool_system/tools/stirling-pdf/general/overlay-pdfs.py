from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def overlay_pdfs(  
    fileInput: Annotated[List[str], "Input file name to be processed. This parameter is required."],  
    overlayFiles: Annotated[List[str], "An array of PDF files to be used as overlays on the base PDF. The order in these files is applied based on the selected mode."],  
    overlayMode: Annotated[str, "The mode of overlaying: 'SequentialOverlay' for sequential application, 'InterleavedOverlay' for round-robin application, 'FixedRepeatOverlay' for fixed repetition based on provided counts. This parameter is required."],  
    counts: Annotated[List[int], "An array of integers specifying the number of times each corresponding overlay file should be applied in the 'FixedRepeatOverlay' mode. This should match the length of the overlayFiles array."],  
    overlayPosition: Annotated[int, "Overlay position 0 is Foreground, 1 is Background. Default is 0."],  
) -> dict:  
    """  
    Overlays PDF files in various modes based on the provided parameters.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "overlay-pdfs",  
        "params": {  
            "fileInput": fileInput,  
            "overlayFiles": overlayFiles,  
            "overlayMode": overlayMode,  
            "counts": counts,  
            "overlayPosition": overlayPosition,  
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