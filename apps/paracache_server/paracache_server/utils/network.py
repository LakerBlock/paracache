import os
import socket

from paracache_server.core.config import get_config
from paracache_server.core.logging import get_logger

logger = get_logger(__name__)

def get_local_ip():  
    try:  
        # Create a socket connection to external address (such as Google's DNS server)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]  # Get local machine IP address
        s.close()  
        return ip  
    except Exception as e:  
        logger.warning(f"Failed to get local IP address: {e}")  
        return "0.0.0.0"  # If retrieval fails, fallback to default value
    
def get_user_url():
    port = get_config("urls.user.port")
    if port is None:  
        raise Exception("User port has not been set.")  
    ip = get_local_ip()
    url = f"http://{ip}:{port}"

    return url

def get_user_tool_url():
    user_url = get_user_url()
    user_tool_url = user_url + '/tool_invoke'
    return user_tool_url