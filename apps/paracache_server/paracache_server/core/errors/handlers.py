"""
Core error handling module - Error handling tools (paracache_server/core/errors/handlers.py)
--------------
Provides error handling decorators and helper functions.

This module contains general mechanisms for handling application exceptions, implementing unified error response formats and processing logic.
Main functions include error mapping, API decorators and general error handling functions, suitable for various service components.

Main features:
1. Unified exception handling mechanism, including logging and standard response format
2. Automatically map exceptions to appropriate HTTP status codes and error messages
3. Support error handling decorators for synchronous and asynchronous API endpoints
4. Provide FastAPI integrated exception handlers

Use cases:
- API endpoints use decorators to automatically handle exceptions
- FastAPI applications register global exception handlers
- Manually capture and format specific exceptions
- Log exceptions and generate consistent error responses

"""

import logging  
import traceback  
import inspect  
import json  
from functools import wraps  
from typing import Callable, Dict, Tuple, Type, Any, Optional, List, Union, TypeVar, cast  

from fastapi import Request, Response, FastAPI  
from fastapi.responses import JSONResponse  
from starlette.exceptions import HTTPException as StarletteHTTPException  

# Import exception types
from .exceptions import (
    paracacheError,
    SessionNotFoundError,
    SessionAlreadyExistsError,
    SessionCreationError,
    SessionExpiredError,
    FileNotFoundError,
    FileAccessError,
    FileFormatError,
    RemoteServerError,
    RemoteConnectionError,
    RemoteInfoRetrievalError,
    RequestValidationError,
    RequestProcessingError,
    RequestTimeoutError,
    RuntimeError,
    ConfigurationError,
    ValidationError,
    PermissionError,
    AuthenticationError
)

# Setup logger
logger = logging.getLogger(__name__)

# Define function type variables
F = TypeVar('F', bound=Callable[..., Any])
AsyncF = TypeVar('AsyncF', bound=Callable[..., Any])

# Error mapping dictionary - maps exception types to handler functions
# Each handler function receives exception instance and returns (status_code, error_message, context) tuple
ErrorHandlerType = Callable[[Exception], Tuple[int, str, Optional[Dict[str, Any]]]]

error_mapping: Dict[Type[Exception], ErrorHandlerType] = {  
    # Session related errors
    SessionNotFoundError: lambda e: (e.status_code, e.message, {"uid": e.uid}),
    SessionAlreadyExistsError: lambda e: (e.status_code, e.message, {"uid": e.uid}),
    SessionCreationError: lambda e: (e.status_code, e.message, {"uid": e.uid, "detail": e.detail}),
    SessionExpiredError: lambda e: (e.status_code, e.message, {"uid": e.uid, "expired_at": e.expired_at}),

    # File related errors
    FileNotFoundError: lambda e: (e.status_code, e.message, {"filename": e.filename}),
    FileAccessError: lambda e: (e.status_code, e.message, {"filename": e.filename, "operation": e.operation}),
    FileFormatError: lambda e: (e.status_code, e.message, {"filename": e.filename}),

    # Remote service related errors
    RemoteServerError: lambda e: (e.status_code, e.message, {"detail": e.detail}),
    RemoteConnectionError: lambda e: (e.status_code, e.message, {"host": e.host, "reason": e.reason}),
    RemoteInfoRetrievalError: lambda e: (e.status_code, e.message, {"server_url": e.server_url, "detail": e.detail}),

    # Request processing related errors
    RequestValidationError: lambda e: (e.status_code, e.message, {"errors": e.errors}),
    RequestProcessingError: lambda e: (e.status_code, e.message, {"detail": e.detail}),
    RequestTimeoutError: lambda e: (e.status_code, e.message, {"timeout": e.timeout}),

    # General errors
    RuntimeError: lambda e: (e.status_code, e.message, {"detail": e.detail}),
    ConfigurationError: lambda e: (e.status_code, e.message, {"detail": e.detail}),
    ValidationError: lambda e: (e.status_code, e.message, e.context),
    PermissionError: lambda e: (e.status_code, e.message, e.context),
    AuthenticationError: lambda e: (e.status_code, e.message, e.context),

    # Built-in exception handling
    ValueError: lambda e: (400, str(e), None),
    KeyError: lambda e: (400, f"Missing key: {str(e)}", None),
    TypeError: lambda e: (400, str(e), None),

    # FastAPI/Starlette exceptions
    StarletteHTTPException: lambda e: (e.status_code, e.detail, None),

    # Default exception handling
    Exception: lambda e: (500, "Internal server error", None),
}  

def format_error_response(  
    status_code: int,  
    message: str,  
    context: Optional[Dict[str, Any]] = None,  
    error_code: Optional[str] = None,  
    output_files: Optional[List[str]] = None  
) -> Dict[str, Any]:  
    """Format unified error response.

    Generate standardized error response dictionary based on input parameters for API error handling.

    Args:
        status_code (int): HTTP status code.
        message (str): Error message content.
        context (Optional[Dict[str, Any]], optional): Error context information. Defaults to None.
        error_code (Optional[str], optional): Error code. Defaults to None.
        output_files (Optional[List[str]], optional): Output file list. Defaults to None.

    Returns:
        Dict[str, Any]: Formatted error response dictionary.
    """
    response = {  
        "status": "fail",  
        "message": message,  
        "output_files": output_files or []  
    }  
    
    if error_code:  
        response["error_code"] = error_code  
        
    if context:  
        response["context"] = context  
        
    return response  

def handle_error(  
    error: Exception,  
    request: Optional[Request] = None,  
    include_context: bool = True,  
    reraise: bool = False  
) -> JSONResponse:  
    """Handle and format different types of exception errors."""
    # For custom paracacheError and its subclasses
    if isinstance(error, paracacheError):
        status_code = error.status_code
        response_data = error.to_dict(include_context=include_context)
    else:
        # For standard exceptions
        status_code = 500
        response_data = {
            "status": "fail",
            "message": str(error),
            "status_code": status_code
        }

    # Log error
    log_message = f"Error Type: {type(error).__name__}, Details: {response_data.get('message')}"
    if status_code >= 500:
        logger.error(log_message)
        logger.error(traceback.format_exc())
    else:
        logger.warning(log_message)

    # Whether to re-raise exception
    if reraise:
        raise error

    # Whether to include context (for non-paracacheError exceptions)
    if include_context and not isinstance(error, paracacheError):
        response_data['context'] = {
            'type': type(error).__name__,
            'module': error.__class__.__module__
        }

    return JSONResponse(  
        status_code=status_code,  
        content=response_data  
    )  

def catch_errors(include_context: bool = True, reraise: bool = False) -> Callable:  
    """Error handling decorator for API endpoint functions.

    Automatically catch and handle exceptions in synchronous and asynchronous functions, generating standardized error responses.

    Args:
        include_context (bool, optional): Whether to include error context. Defaults to True.
        reraise (bool, optional): Whether to re-raise exceptions. Defaults to False.

    Returns:
        Callable: Decorated function wrapper.

    Example:
        >>> @catch_errors()
        >>> async def example_endpoint(param1: str):
        >>>     # Function implementation
        >>>     pass
    """
    def decorator(func: Callable) -> Callable:  
        if inspect.iscoroutinefunction(func):  
            @wraps(func)  
            async def async_wrapper(*args, **kwargs):  
                try:  
                    return await func(*args, **kwargs)  
                except Exception as e:
                    # Get request object (if exists)
                    request = kwargs.get("request")
                    return handle_error(  
                        e,   
                        request=request,   
                        include_context=include_context,   
                        reraise=reraise  
                    )  
            return async_wrapper  
        else:  
            @wraps(func)  
            def sync_wrapper(*args, **kwargs):  
                try:  
                    return func(*args, **kwargs)  
                except Exception as e:
                    # Get request object (if exists)
                    request = kwargs.get("request")
                    return handle_error(  
                        e,   
                        request=request,   
                        include_context=include_context,   
                        reraise=reraise  
                    )  
            return sync_wrapper  
    return decorator  

def api_error_handler(  
    include_context: bool = True,  # Let hold_context parameter default to True
):
    async def handler(request: Request, exc: paracacheError) -> JSONResponse:
        """FastAPI exception handler.

        Used to register to FastAPI application, handling paracacheError exceptions not caught by catch_errors decorator.

        Args:
            request: FastAPI request object
            exc: Caught paracacheError exception

        Returns:
            JSONResponse: Standardized JSON response
        """
        logger.error(f"API error in {request.url.path}: {exc.message}")

        # Decide whether to include context based on include_context value
        response_data = format_error_response(
            status_code=exc.status_code,
            message=exc.message,
            context=exc.context if include_context else None,  # Include context as needed
            error_code=exc.error_code
        )
        return JSONResponse(  
            status_code=exc.status_code,  
            content=response_data  
        )  

    return handler  

def setup_exception_handlers(app: FastAPI, include_context: bool = True) -> None:  
    """Setup FastAPI application exception handlers.

    Args:
        app: FastAPI application instance
        include_context: Whether to include context data in error responses

    Examples:
        >>> from fastapi import FastAPI
        >>> app = FastAPI()
        >>> setup_exception_handlers(app, include_context=False)  # Dynamically control whether to include context
    """
    # Register exception handlers and pass include_context parameter as needed
    app.add_exception_handler(paracacheError, api_error_handler(include_context))

    # Handle StarletteHTTPException
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> Response:
        return await api_error_handler(include_context)(request, paracacheError(exc.detail))

    # Handle all other exceptions
    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception) -> Response:
        return await api_error_handler(include_context)(request, paracacheError(str(exc)))

def safe_execute(  
    func: Callable[..., Any],  
    *args: Any,  
    **kwargs: Any  
) -> Any:  
    """Safe execution function, converts exceptions to paracacheError.

    Execute function and catch any exceptions, if exception occurs:
      - If reraise is True, throw original exception;
      - Otherwise return default value.

    Args:
        func: Function to execute
        *args: Positional arguments passed to function
        **kwargs: Keyword arguments passed to function, which can include:
              - default: Default return value when exception occurs
              - reraise: Whether to re-raise converted exception

    Returns:
        Function execution result or default value
    """
    default_value = kwargs.pop("default", None)  
    reraise = kwargs.pop("reraise", False)  
    try:  
        return func(*args, **kwargs)  
    except Exception as e:  
        logger.error(f"Error in safe_execute: {str(e)}")  
        if reraise:  
            raise e  
        return default_value  