import argparse  
import uvicorn  
from .user_api import create_app  
from paracache.core.logging import setup_logging, get_logger 

from paracache.utils.network import get_local_ip  
from paracache.core.config import get_config

logger = get_logger(__name__)

def run_user_service(host = get_local_ip(), port = get_config("urls.user.port",8000), log_level = "info", api_mode = "auto"):
    setup_logging(log_level=log_level)
    app = create_app(host=host, port=port, api_mode=api_mode)
    uvicorn.run(app, host=host, port=port, log_level=log_level.lower())

def main():  
    parser = argparse.ArgumentParser(description="Paracache User Service")  
    parser.add_argument("--host", type=str, default=get_local_ip(), help="Host to bind")  
    parser.add_argument("--port", type=int, default=get_config("urls.user.port",8000), help="Port to bind")  
    parser.add_argument("--log-level", type=str, default="info", help="Logging level")  
    args = parser.parse_args()  
    run_user_service(args.host, args.port, args.log_level)  

if __name__ == "__main__":  
    main()  