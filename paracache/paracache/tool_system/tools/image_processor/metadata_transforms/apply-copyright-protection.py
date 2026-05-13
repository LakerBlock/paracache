from langchain.tools import tool  
from typing import Annotated, List  
import requests  
from paracache.utils.user_uid import get_user_uid
from paracache.utils.request_timeout import get_timeout   
from paracache.tool_system.tools.config import USER_TOOL_URL, FILE_KEY_NAME   

@tool  
def apply_copyright_protection(  
    fileInput: Annotated[List[str], "Input file to be operated."],  
    protectionLevel: Annotated[str, "Copyright protection intensity. Options: LIGHT, MODERATE, AGGRESSIVE. Default: 'MODERATE'."],  
    protectionMethodsList: Annotated[str, "Comma-separated list of protection techniques (e.g., VISIBLE_WATERMARK, INVISIBLE_WATERMARK, DIGITAL_SIGNATURE, METADATA_TRACKING, PIXEL_NOISE)."],  
    useVisibleWatermark: Annotated[bool, "Apply visible watermark protection. Default: false."] = False,  
    useInvisibleWatermark: Annotated[bool, "Apply invisible watermark protection. Default: false."] = False,  
    useDigitalSignature: Annotated[bool, "Apply digital signature protection. Default: false."] = False,  
    useMetadataTracking: Annotated[bool, "Apply metadata tracking protection. Default: false."] = False,  
    usePixelNoise: Annotated[bool, "Apply pixel noise protection. Default: false."] = False  
) -> dict:  
    """  
    Advanced copyright protection for images.  
    """  

    uid = get_user_uid()  
    timeout = get_timeout()
  
    payload = {  
        "uid": uid,  
        "tool_name": "apply-copyright-protection",  
        "params": {  
            "fileInput": fileInput,  
            "protectionLevel": protectionLevel,  
            "protectionMethodsList": protectionMethodsList,  
            "useVisibleWatermark": useVisibleWatermark,  
            "useInvisibleWatermark": useInvisibleWatermark,  
            "useDigitalSignature": useDigitalSignature,  
            "useMetadataTracking": useMetadataTracking,  
            "usePixelNoise": usePixelNoise,  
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