from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def detect_edges(  
    fileInput: Annotated[List[str], "Input image for edge detection, specified as filenames."],  
    edgeAlgorithm: Annotated[str, "Edge detection method. Options: 'SOBEL', 'CANNY', 'LAPLACIAN', 'PREWITT', 'ROBERTS'. Default: 'CANNY'."] = "CANNY",  
    edgeColor: Annotated[str, "Color of detected edges in hex format. Must match pattern: ^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$. Default: '#000000'."] = "#000000"  
) -> dict:  
    """  
    Advanced edge detection and tracing.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "detect-edges",  
        "params": {  
            "fileInput": fileInput,  
            "edgeAlgorithm": edgeAlgorithm,  
            "edgeColor": edgeColor,  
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