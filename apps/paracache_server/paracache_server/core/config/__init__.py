"""
Core configuration module (paracache_server/core/config/__init__.py)
--------------
Provides unified configuration access interface based on ConfigLoader implementation.

This module wraps the underlying configuration loader as simple function interfaces, enabling applications
to conveniently access and modify global configuration. All functions operate on the same
ConfigLoader instance, ensuring configuration consistency.

Typical usage:
    from paracache_server.core.config import get_config, update_config

    # Get configuration value with default value
    debug = get_config("server.debug", False)

    # Update configuration
    update_config("logging.level", "DEBUG")
"""

import os  
from pathlib import Path  
from typing import Any, Optional, Dict  

from .loader import ConfigLoader  

# Configuration constants
SERVER_CONFIG = "server"
USER_CONFIG = "user"

# Create global singleton ConfigLoader instance
_config_loader = ConfigLoader()

# Determine and export configuration directory path
config_dir = str(_config_loader._config_dir)


def get_config(key: Optional[str] = None, default: Any = None) -> Any:  
    """
    Get configuration value.

    Supports using dot notation to access nested configuration, such as "server.port".
    If configuration item does not exist, returns provided default value.

    Args:
        key: Configuration key, use dot notation to represent nested configuration; if None, returns entire configuration
        default: Default value returned when configuration item does not exist

    Returns:
        Configuration value or default value

    Examples:
        >>> port = get_config("server.port", 8080)
        >>> debug = get_config("server.debug", False)
    """
    return _config_loader.get(key, default)  


def load_config(config_path: Optional[str] = None, config_name: Optional[str] = None) -> None:
    """
    Load configuration file.

    Load configuration in priority order and apply environment variable overrides.

    Args:
        config_path: Complete path to configuration file, highest priority
        config_name: Configuration name (without path and extension), e.g. "production"

    Examples:
        >>> # Load default configuration
        >>> load_config()
        >>> # Load specific environment configuration
        >>> load_config(config_name="production")
        >>> # Load specified file
        >>> load_config(config_path="/path/to/my/config.json")
    """
    _config_loader.load(config_path=config_path, config_name=config_name)  


def update_config(key: str, value: Any) -> None:
    """
    Update configuration value.

    Update specific configuration item, supports using dot notation to update nested configuration.

    Args:
        key: Configuration key, use dot notation for nested configuration
        value: New value to set

    Examples:
        >>> update_config("server.port", 9000)
        >>> update_config("logging.level", "DEBUG")
    """
    _config_loader.set(key, value)  


def reset_config() -> None:  
    """
    Reset configuration to default values.

    Clear all loaded configuration and restore to initial default state.
    This method is mainly used for testing scenarios.

    Examples:
        >>> reset_config()
    """
    _config_loader.reset()  


def get_full_config() -> Dict[str, Any]:  
    """
    Get complete configuration dictionary.

    Returns current active complete configuration dictionary, including all configuration items.

    Returns:
        Dict[str, Any]: Complete configuration dictionary

    Examples:
        >>> config = get_full_config()
        >>> print(config["server"]["port"])
    """
    return _config_loader.get()  
