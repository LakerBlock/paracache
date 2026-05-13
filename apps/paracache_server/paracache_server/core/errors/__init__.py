"""
Core error handling module (paracache_server/core/errors/__init__.py)
--------------
Export all error handling related classes and functions, providing unified error handling interface.

This module is the public entry point of the error handling system, exporting all exception types,
error handling tools and helper functions needed in the application. By centrally exporting APIs, it simplifies the import experience and improves code readability.

Main features:
1. Unified export of all exception classes and error handling tools
2. Provide comprehensive error handling decorators and utility functions
3. Support API endpoint exception handling and logging
4. Consistent error response format and status code mapping

Use cases:
- Import and throw specific exceptions in service code
- Use error handling decorators in API endpoints
- Configure FastAPI application exception handling
- Handle third-party library exceptions and convert to application-specific exceptions

"""

#=========================================================
# Export all exception classes from exceptions module
#=========================================================
from .exceptions import (
    # Base exception classes
    paracacheError,

    # Session related exceptions
    SessionError,
    SessionNotFoundError,
    SessionAlreadyExistsError,
    SessionCreationError,
    SessionExpiredError,

    # File related exceptions
    FileError,
    FileNotFoundError,
    FileAccessError,
    FileFormatError,

    # Remote service related exceptions
    RemoteServiceError,
    RemoteServerError,
    RemoteConnectionError,
    RemoteInfoRetrievalError,
    RemoteRequestError,

    # Request processing related exceptions
    RequestError,
    RequestValidationError,
    RequestProcessingError,
    RequestTimeoutError,

    # General runtime exceptions
    RuntimeError,
    ConfigurationError,
    ValidationError,
    ValueError,

    # Permission related exceptions
    PermissionError,
    AuthenticationError
)

#=========================================================
# Export utility functions and decorators from handlers module
#=========================================================
from .handlers import (
    handle_error,            # General error handling function

    catch_errors,            # Exception catching decorator  (direct use)

    api_error_handler,       # API error handler

    setup_exception_handlers, # Setup FastAPI exception handlers  (direct use)

    safe_execute             # Safe execution function
)

# Define API version and default error response format
__version__ = "1.0.0"
DEFAULT_RESPONSE_FORMAT = {
    "status": "string",  # "success" or "fail"
    "message": "string",  # Success or failure message
    "error_code": "string (optional)",  # Error code, only appears on failure
    "context": "object (optional)",  # Error context, only appears on failure
    "output_files": "array"  # Output file list, may be empty
}