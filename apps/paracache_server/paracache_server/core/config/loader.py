"""
Configuration Loader Module (paracache_server/core/config/loader.py)
--------------
Responsible for loading configurations from different sources and providing unified access interface.

This module implements core logic for configuration reading, parsing and access, supporting multi-environment
deployment and flexible configuration hierarchy. Configuration loading follows clear priority order and supports
configuration merging.

Main Features:
1. Find and load configuration files from multiple locations
2. Support configuration merging and priority override
3. Provide dot notation access to nested configurations
4. Maintain default configuration as fallback

Configuration Search Order:
1. Directly specified configuration file path
2. Kubernetes mounted configuration (/etc/config/config.json)
3. Configuration name specified by environment variable
4. Specified configuration file in project config directory
5. default.json in project config directory
6. Default built-in configuration

Typical Use Cases:
- Initialize configuration at application startup
- Multi-environment deployment (development, testing, production)
- Containerized deployment using mounted configuration
- Override specific configuration items during development and testing

"""

import os  
import json  
import logging
from pathlib import Path  
from typing import Dict, Any, Optional, Union, List  

from .defaults import DEFAULT_CONFIG  

logger = logging.getLogger(__name__)

CONFIG_ENV_VAR = "PARACACHE_CONFIG"
CONFIG_DIR_ENV_VAR = "PARACACHE_CONFIG_DIR"
ENV_VAR = "PARACACHE_ENV"
K8S_CONFIG_PATH = "/etc/config/config.json"
DEFAULT_CONFIG_NAME = "base"
DEFAULT_ENV = "development"


class ConfigLoader:
    """Class responsible for loading, merging and providing application configuration.

    ConfigLoader handles the entire lifecycle of configuration, from discovering and loading
    configuration files to providing access interface. Supports layered configuration,
    environment-specific settings and runtime overrides.

    Typical Usage:
        loader = ConfigLoader()
        loader.load()  # Load configuration
        port = loader.get("server.port", 8001)  # Get configuration value

    Attributes:
        _config: Current active configuration dictionary
        _loaded: Flag indicating whether configuration has been loaded from external sources
        _config_dir: Path to configuration file directory
        _environment: Current runtime environment (development, testing, production, etc.)
        _strict_mode: Whether to strictly throw exceptions on configuration errors
    """
    
    def __init__(self) -> None:  
        """Initialize configuration loader instance.

        Create a new configuration loader, initialized with a deep copy of default configuration.
        Configuration is lazy-loaded on first access unless explicitly calling load() method.

        Configuration loader is typically used as singleton throughout the application,
        accessed through functions exported by config/__init__.py module.
        """
        self._config = DEFAULT_CONFIG.copy()  # Use copy of default configuration
        self._loaded = False  # Mark whether configuration has been loaded
        self._environment = self._detect_environment()
        self._strict_mode = os.environ.get('PARACACHE_STRICT_CONFIG', '').lower() in ('1', 'true', 'yes')

        # Determine configuration directory
        self._config_dir = self._get_config_directory()
        logger.debug(f"Using config directory: {self._config_dir}")  
    
    def _detect_environment(self) -> str:  
        """Detect current runtime environment.

        Determine current runtime environment based on environment variables, defaults to development.

        Returns:
            str: Environment name (development, testing, staging, production)
        """
        env = os.environ.get(ENV_VAR, DEFAULT_ENV).lower()  
        valid_envs = ['development', 'testing', 'staging', 'production']  
        if env not in valid_envs:  
            logger.warning(f"Invalid environment '{env}', falling back to '{DEFAULT_ENV}'")  
            env = DEFAULT_ENV  
        logger.info(f"Detected environment: {env}")  
        return env  
    
    def _get_config_directory(self) -> Path:  
        """Determine the path of configuration file directory.

        Search for configuration directory in the following order:
        1. Environment variable PARACACHE_CONFIG_DIR
        2. config/ directory under project root
        3. System configuration directory (/etc/paracache/)

        Returns:
            Path: Path object of configuration directory
        """
        # Check environment variable
        env_config_dir = os.environ.get(CONFIG_DIR_ENV_VAR)
        if env_config_dir and os.path.isdir(env_config_dir):
            logger.info(f"Using config directory from environment variable: {env_config_dir}")
            return Path(env_config_dir)

        # Check project configuration directory
        # Trace back to project root from current file location (loader.py)
        root_dir = Path(__file__).parents[3]  # Project root directory
        project_config_dir = root_dir / "config"
        if project_config_dir.is_dir():
            logger.info(f"Using project config directory: {project_config_dir}")
            return project_config_dir

        # Check system configuration directory
        system_config_dir = Path("/etc/paracache")
        if system_config_dir.is_dir():
            logger.info(f"Using system config directory: {system_config_dir}")
            return system_config_dir

        # If none exist, use project configuration directory and create it
        project_config_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Created and using project config directory: {project_config_dir}")  
        return project_config_dir  
    
    def _get_config_paths(self) -> List[Path]:  
        """Build configuration file path list sorted by priority.

        Determine configuration file paths by priority from low to high:
        1. Base configuration (base.json)
        2. Environment-specific configuration (e.g. development.json)
        3. Local override (local.json, not included in version control)
        4. Kubernetes mounted configuration
        5. Configuration file specified by environment variable

        Returns:
            List[Path]: Configuration file path list sorted by priority from low to high
        """
        paths = []  
        
        # 1. Base configuration (lowest priority)
        base_config = self._config_dir / f"{DEFAULT_CONFIG_NAME}.json"
        if base_config.exists():
            paths.append(base_config)

        # 2. Environment-specific configuration
        env_config = self._config_dir / f"{self._environment}.json"
        if env_config.exists():
            paths.append(env_config)

        # 3. Local development override
        local_config = self._config_dir / "local.json"
        if local_config.exists():
            paths.append(local_config)

        # 4. Kubernetes mounted configuration
        k8s_path = Path(K8S_CONFIG_PATH)
        if k8s_path.exists():
            paths.append(k8s_path)

        # 5. Configuration file path from environment variable (highest priority)
        if os.environ.get(CONFIG_ENV_VAR):  
            env_path = Path(os.environ[CONFIG_ENV_VAR])  
            if env_path.exists():  
                paths.append(env_path)  
            else:  
                logger.warning(f"Config file specified in environment variable does not exist: {env_path}")  
            
        return paths  
    
    def load(self, config_path: Optional[str] = None, config_name: Optional[str] = None) -> None:  
        """Load configuration files.

        Find and load configuration files by priority. Configuration merging follows the following priority (from low to high):
        1. Default built-in configuration (DEFAULT_CONFIG)
        2. Base configuration file (config/base.json)
        3. Environment-specific configuration (config/{environment}.json)
        4. Local configuration override (config/local.json)
        5. Kubernetes mounted configuration (/etc/config/config.json)
        6. Configuration file specified by environment variable
        7. File directly specified through config_path parameter

        When a valid configuration file is found, its content will be recursively merged with existing configuration.
        After loading configuration files, environment variable overrides will be applied.

        Args:
            config_path: Complete path of configuration file, highest priority
            config_name: Configuration name (without path and extension), such as "production", "development"

        Raises:
            Exception: Thrown when configuration file exists but cannot be parsed correctly
        """
        # Reset to default configuration
        self._config = DEFAULT_CONFIG.copy()

        # If config_path is directly specified, only load that file (highest priority, ignore other files)
        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    loaded_config = json.load(f)
                    # Recursively merge configuration
                    self._update_recursive(self._config, loaded_config)
                logger.info(f"Loaded configuration exclusively from direct path: {config_path}")

                # Apply environment variable overrides
                self._apply_env_overrides()
                self._loaded = True  
                return  
            except json.JSONDecodeError as e:  
                logger.error(f"Invalid JSON in config file {config_path}: {e}")  
                if self._strict_mode:  
                    raise  
            except Exception as e:  
                logger.error(f"Error loading config from {config_path}: {e}")  
                if self._strict_mode:  
                    raise  
        
        # Otherwise, get all configuration file paths
        paths_to_load = list(self._get_config_paths())

        # If config_name is specified, add corresponding configuration file
        if config_name:
            named_path = self._config_dir / f"{config_name}.json"
            if named_path.exists() and named_path not in paths_to_load:
                paths_to_load.append(named_path)
                logger.info(f"Adding named config to load list: {named_path}")

        # Load configuration files in priority order
        loaded_files = []  
        for path in paths_to_load:  
            try:  
                logger.info(f"Loading config from: {path}")  
                with open(path, "r", encoding="utf-8") as f:  
                    loaded_config = json.load(f)  
                    # Recursively merge configuration
                    self._update_recursive(self._config, loaded_config)
                loaded_files.append(str(path))  
            except json.JSONDecodeError as e:  
                logger.error(f"Invalid JSON in config file {path}: {e}")  
                if self._strict_mode:  
                    raise  
            except Exception as e:  
                logger.error(f"Error loading config from {path}: {e}")  
                if self._strict_mode:  
                    raise  
        
        if loaded_files:  
            logger.info(f"Loaded configuration from files: {', '.join(loaded_files)}")  
        else:  
            logger.warning("No configuration files were loaded, using defaults")  
        
        # Apply environment variable overrides
        self._apply_env_overrides()  
        
        self._loaded = True   

    def _apply_env_overrides(self, prefix: str = "PARACACHE_") -> None:  
        """Apply configuration overrides from environment variables."""
        logger.debug("Applying environment variable overrides")  
        
        special_env_vars = [CONFIG_ENV_VAR, CONFIG_DIR_ENV_VAR]  
        
        for env_var, value in os.environ.items():  
            if env_var.startswith(prefix) and len(env_var) > len(prefix):  
                if env_var in special_env_vars:  
                    logger.debug(f"Skipping special environment variable: {env_var}")  
                    continue  
                    
                # Parse environment variable name
                var_suffix = env_var[len(prefix):]
                parts = []

                # Process parts one by one, explicitly identify double underscores
                i = 0
                current_part = []
                while i < len(var_suffix):
                    if i + 1 < len(var_suffix) and var_suffix[i:i+2] == '__':
                        # Found double underscore, add actual underscore to current part
                        current_part.append('_')
                        i += 2  # Skip two characters
                    elif var_suffix[i] == '_':
                        # Single underscore as separator, end current part
                        if current_part:
                            parts.append(''.join(current_part).lower())
                            current_part = []
                        i += 1
                    else:
                        # Add normal characters directly
                        current_part.append(var_suffix[i])
                        i += 1

                # Add last part
                if current_part:
                    parts.append(''.join(current_part).lower())

                # Join all parts
                config_path = '.'.join(parts)
                
                logger.info(f"Overriding config from environment: {env_var}={value} → {config_path}")  
                converted_value = self._convert_env_value(config_path, value)  
                self.set(config_path, converted_value)  

    def _convert_env_value(self, config_path: str, value: str) -> Any:  
        """Try to convert environment variable value to appropriate type.

        Convert string value to more suitable type based on type in existing configuration or detected value format.

        Args:
            config_path: Configuration path, used to check type of existing value
            value: String value to convert

        Returns:
            Converted value, may be string, integer, float, boolean or list
        """
        # Check type of existing value
        existing_value = self._get_nested(config_path, None)

        # If existing value exists and is not string, try to convert to same type
        if existing_value is not None:  
            if isinstance(existing_value, bool):  
                return value.lower() in ('true', 'yes', '1', 'on')  
            elif isinstance(existing_value, int):  
                try:  
                    return int(value)  
                except ValueError:  
                    logger.warning(f"Could not convert '{value}' to int for {config_path}")  
            elif isinstance(existing_value, float):  
                try:  
                    return float(value)  
                except ValueError:  
                    logger.warning(f"Could not convert '{value}' to float for {config_path}")  
            elif isinstance(existing_value, list):  
                # Simply split by comma
                return [item.strip() for item in value.split(',')]

        # If no existing value or conversion failed, try to auto-detect type
        if value.lower() in ('true', 'yes', 'on', 'false', 'no', 'off'):  
            return value.lower() in ('true', 'yes', 'on', '1')  
        elif value.isdigit():  
            return int(value)  
        elif value.replace('.', '', 1).isdigit() and value.count('.') == 1:  
            return float(value)  
        
        # Return string by default
        return value

    def _determine_config_path(self, config_path: Optional[str], config_name: Optional[str]) -> Optional[Path]:  
        """Determine configuration file path to load.

        Determine which configuration file should be loaded based on provided parameters and environment.

        Args:
            config_path: Complete path of configuration file
            config_name: Configuration name (without path and extension)

        Returns:
            Path: Determined configuration file path, returns None if no valid path found
        """
        # Directly specified path has highest priority
        if config_path and os.path.exists(config_path):
            return Path(config_path)

        # Check Kubernetes configuration
        k8s_path = Path(K8S_CONFIG_PATH)
        if k8s_path.exists():
            return k8s_path

        # Get configuration name from environment variable or parameter
        config_name = config_name or os.environ.get(CONFIG_ENV_VAR, DEFAULT_CONFIG_NAME)

        # Build configuration file path
        named_config_path = self._config_dir / f"{config_name}.json"
        if named_config_path.exists():
            return named_config_path

        # Fall back to default configuration
        default_config_path = self._config_dir / f"{DEFAULT_CONFIG_NAME}.json"
        if default_config_path.exists():
            return default_config_path

        # Configuration file not found
        return None
    
    def _update_recursive(self, base: Dict[str, Any], update: Dict[str, Any]) -> None:  
        """Recursively update dictionary, intelligently merge configuration.

        Recursively merge two dictionaries:
        - For dictionary type values, recursively merge sub-dictionaries
        - For other types, new value replaces old value
        - Keep existing keys in base dictionary if they don't exist in update dictionary

        Args:
            base: Base configuration dictionary (will be updated)
            update: New configuration dictionary (provides new values)
        """
        for key, value in update.items():  
            if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                # If both sides are dictionaries, recursively merge
                self._update_recursive(base[key], value)
            else:
                # Otherwise directly replace value
                base[key] = value
    
    def get(self, key: Optional[str] = None, default: Any = None) -> Any:  
        """Get configuration value.

        Supports using dot notation to access nested configuration. For example, "server.port" will access
        self._config["server"]["port"]. If configuration item is not found, returns provided default value.

        On first call, if configuration has not been loaded yet, will trigger automatic loading.

        Args:
            key: Configuration key, use dot notation to access nested configuration, None returns entire configuration
            default: Default value returned when configuration item does not exist

        Returns:
            Any: Configuration value or provided default value

        Examples:
            >>> # Get server port
            >>> port = config_loader.get("server.port", 8001)
            >>> # Get nested configuration
            >>> cache_size = config_loader.get("tools.database.cache_size", 1000)
            >>> # Get entire configuration dictionary
            >>> all_config = config_loader.get()
        """
        # Ensure configuration has been loaded at least once
        if not self._loaded:
            self.load()

        # If no key specified, return entire configuration
        if key is None:
            return self._config

        # Handle dot notation
        return self._get_nested(key, default)
    
    def _get_nested(self, key: str, default: Any) -> Any:  
        """Get value from nested dictionary.

        Use dot-separated path to find value in nested dictionary.

        Args:
            key: Configuration path using dot notation (e.g. "server.port")
            default: Value returned when key does not exist

        Returns:
            Any: Found configuration value or default value
        """
        parts = key.split('.')  
        value = self._config  
        
        for part in parts:  
            if isinstance(value, dict) and part in value:  
                value = value[part]  
            else:  
                return default  
        
        return value  
    
    def set(self, key: str, value: Any) -> None:  
        """Set configuration value.

        Update specific value in configuration. Supports using dot notation to set nested configuration items.
        If intermediate nested path does not exist, will create necessary dictionary structure.

        Args:
            key: Configuration key, use dot notation to represent nested configuration (e.g. "server.timeout.read")
            value: New value to set

        Raises:
            ValueError: If key is empty or None

        Examples:
            >>> # Set port number
            >>> config_loader.set("server.port", 9000)
            >>> # Set nested configuration
            >>> config_loader.set("logging.level", "debug")
        """
        if not key:  
            raise ValueError("Config key cannot be empty")  
        
        parts = key.split('.')  
        current = self._config  
        
        # Traverse path until second to last part
        for i, part in enumerate(parts[:-1]):
            # If path does not exist or is not dictionary, create new dictionary
            if part not in current or not isinstance(current[part], dict):
                current[part] = {}
            current = current[part]

        # Set final value
        current[parts[-1]] = value

        # Key modification: mark as loaded to prevent auto-reload when get() is called
        self._loaded = True
    
    def reset(self) -> None:  
        """Reset configuration to default values.

        Clear all loaded configuration and restore to initial default state.
        This method is mainly used for testing or scenarios requiring reconfiguration.

        Examples:
            >>> # Reset all configuration
            >>> config_loader.reset()
            >>> # Then can load new configuration
            >>> config_loader.load(config_name="test")
        """
        self._config = DEFAULT_CONFIG.copy()  
        self._loaded = False  
        logger.debug("Config has been reset to defaults")  