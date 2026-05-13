"""
Default Configuration Values (paracache/core/config/defaults.py)
--------------
Define default configuration values for the application.

This module contains the default configuration dictionary for the entire application,
serving as the foundation of the configuration system. These default values are used
when users don't specify specific configuration files or values, ensuring the
application can work normally with minimal configuration.

Configuration is organized as nested dictionary structure, reflecting the configuration
needs of different application components. Each configuration section should maintain
logical grouping and include sufficient comments explaining the purpose of each parameter.

Use Cases:
- Quick startup in development environment
- Base template for user custom configuration
- Provide reasonable fallback values when configuration items are missing
- Document necessary configuration items
"""

# Default configuration dictionary
DEFAULT_CONFIG = {
    # URL configuration
    "urls": {
        "user": {
            "host": "0,0,0,0",
            "port": 8000,
            "url": "http://0.0.0.0:8000",
        },
        "server": {
            "host": "0,0,0,0",
            "port": 8001,
            "url": "http://0.0.0.0:8001",
        },
    },
    "pod_finder": {
        "namespace": "tool-env",  # Namespace environment
        "server_label_key": "label_app",  # Use label to query server
        "server_label_value": "server-backend",  # Find server by label name
        "app_label_key": "label_app",  # Query pod by app name
        "server_port_key": "label_port",  # Query exposed port from server
        "server_port_value_default": 8001,
    },
    "tool_warehouse": {
        "raw_tool_db": "raw_tool_info.json",
        "enhanced_tool_db": "enhanced_tool_info.json",
        "vector_db": "vector_db",
    },
}
