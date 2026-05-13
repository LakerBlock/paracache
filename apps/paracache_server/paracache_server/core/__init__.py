"""
Core Module (paracache_server/core/__init__.py)
--------------
Provides core functionality and components for the paracache framework.

This module is the core entry point for the entire framework, exporting all core components
so they can be accessed through simple import paths:
from paracache_server.core import load_config, get_logger, catch_errors

The core module contains three main subsystems:
1. Configuration System: Manages loading, accessing, and modifying application configuration
2. Error Handling System: Provides unified exception types and error handling mechanisms
3. Logging System: Provides unified logging tools and formatting functionality

Through this centralized export approach, application code can use concise import statements
while gaining access to all functionality provided by the core module.

"""

#=========================================================  
# Export configuration system components
#=========================================================
from .config import (
    # Configuration loading and access functions
    load_config,     # Load configuration file
    get_config,      # Get configuration value
    update_config,   # Update configuration value
    reset_config,    # Reset configuration

    # Configuration constants and paths
    config_dir,      # Configuration directory path

    # Configuration key constants
    SERVER_CONFIG,   # Server configuration key
    USER_CONFIG,     # User configuration key
)

#=========================================================  
# Export error handling system components
#=========================================================
from .errors import (
    # Base exception classes
    paracacheError,           # Base class for all exceptions

    # Session-related exceptions
    SessionError,            # Session error base class
    SessionNotFoundError,    # Session not found
    SessionAlreadyExistsError, # Session already exists
    SessionCreationError,    # Session creation failed
    SessionExpiredError,     # Session expired

    # File-related exceptions
    FileError,               # File error base class
    FileNotFoundError,       # File not found
    FileAccessError,         # File access failed
    FileFormatError,         # File format error

    # Remote service-related exceptions
    RemoteServiceError,      # Remote service error base class
    RemoteServerError,       # Remote server error
    RemoteConnectionError,   # Remote connection error
    RemoteInfoRetrievalError, # Remote information retrieval failed

    # Request processing-related exceptions
    RequestError,            # Request error base class
    RequestValidationError,  # Request validation error
    RequestProcessingError,  # Request processing error
    RequestTimeoutError,     # Request timeout error

    # General runtime exceptions
    RuntimeError,            # Runtime error
    ConfigurationError,      # Configuration error
    ValidationError,         # Validation error

    # Permission-related exceptions
    PermissionError,         # Permission error
    AuthenticationError,     # Authentication error

    # Error handling tools
    handle_error,            # Generic error handling function
    catch_errors,            # Exception catching decorator
    api_error_handler,       # API error handler
    setup_exception_handlers, # Setup FastAPI exception handlers
    safe_execute             # Safe execution function
)

#=========================================================  
# Export logging system components
#=========================================================
from .logging import (
    # Logging configuration and retrieval
    setup_logging,           # Configure global logging system
    get_logger,              # Get configured logger
    root_logger,             # Pre-configured root logger

    # Logging context and tools
    log_context,             # Logging context manager
    log_execution_time,      # Execution time logging decorator
    log_exceptions,          # Exception logging decorator
)


# Export common constants
APP_NAME = "paracache_server"