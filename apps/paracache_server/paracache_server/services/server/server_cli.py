import argparse
import uvicorn
from .server_api import create_app
from paracache_server.core.logging import setup_logging

from paracache_server.utils.network import get_local_ip
from paracache_server.core.config import get_config

def run_server_service(host = get_local_ip(), port = get_config("urls.server.port",8001), log_level = "info"):
    # Setup logging
    setup_logging(log_level=log_level)
    # Create application
    app = create_app(host=host, port=port)
    # Run service
    uvicorn.run(app, host=host, port=port)

def main():  
    parser = argparse.ArgumentParser(description="Paracache Server Service")
    parser.add_argument("--host", type=str, default=get_local_ip(), help="Host to bind")  
    parser.add_argument("--port", type=int, default=get_config("urls.server.port",8001), help="Port to bind")  
    parser.add_argument("--log-level", type=str, default="info", help="Logging level")  
    args = parser.parse_args()  
    run_server_service(args.host, args.port, args.log_level)  

if __name__ == "__main__":  
    main()  