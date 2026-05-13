"""
Core error handling module - Exception class definitions (paracache_server/core/errors/exceptions.py)
--------------
Define all exception classes and exception hierarchy used in the application.

This module is the foundation of the error handling system, providing a set of structured exception classes to represent
various error conditions that may occur in the application. All exception classes inherit from the base paracacheError,
ensuring unified error handling approach.

Main features:
1. Exception hierarchy reflects error categories and domains
2. Each exception class contains appropriate status codes and detailed information
3. Exception constructor design simplifies error creation process
4. Support additional metadata for debugging and logging

Use cases:
- Service components can throw semantically clear error types
- Error handling mechanisms provide unified error responses based on this
- Clients can identify and handle specific types of errors
- System monitoring can classify and alert based on error types

"""

from typing import Optional, Dict, Any, List, Union  


class paracacheError(Exception):  
    """Base class for all paracache exceptions.

    This base class provides basic attributes and behaviors shared by all custom exceptions.
    Includes error messages, HTTP status codes, error codes and additional context data.

    Attributes:
        message: Human-readable error message
        status_code: Related HTTP status code
        error_code: Application internal error code (optional)
        context: Additional data dictionary containing error context

    Examples:
        >>> raise paracacheError("General error")
        >>> raise paracacheError("Configuration error", status_code=400, error_code="CONFIG_001")
        >>> raise paracacheError("Data error", context={"field": "username", "value": "invalid"})
    """
    
    def __init__(self, message: str, status_code: int = 500,   
                 error_code: Optional[str] = None,  
                 context: Optional[Dict[str, Any]] = None):  
        """Initialize base exception.

        Args:
            message: Error description
            status_code: HTTP status code (default 500)
            error_code: Optional application internal error code
            context: Optional error context data
        """
        self.message = message  
        self.status_code = status_code  
        self.error_code = error_code  
        self.context = context or {}  
        super().__init__(self.message)  
    
    def to_dict(self, include_context: bool = True) -> Dict[str, Any]:  
        """Convert exception to serializable dictionary.

        Provide standardized exception representation for API responses or logging.

        Args:
            include_context: Whether to include context information. Defaults to True.

        Returns:
            Dict: Dictionary containing exception details
        """
        result = {  
            "status": "fail",  
            "message": self.message,  
            # "status_code": self.status_code  
        }  
        
        # if self.error_code:  
        #     result["error_code"] = self.error_code  
        
        # Decide whether to add context based on include_context parameter
        if include_context and self.context:
            result["context"] = self.context

        # If no context but still need additional information, can add default context
        elif include_context and not self.context:
            result["context"] = {  
                'type': type(self).__name__,  
                'module': self.__class__.__module__  
            }  
                
        return result  


#=========================================================
# Session related exceptions
#=========================================================

class SessionError(paracacheError):  
    """Base class for session related errors.

    Represents all errors related to user session management.

    Examples:
        >>> raise SessionError("Session operation failed")
    """
    def __init__(self, message: str, status_code: int = 400,   
                error_code: Optional[str] = None,   
                context: Optional[Dict[str, Any]] = None):  
        """Initialize session error.

        Args:
            message: Error description
            status_code: HTTP status code (default 400)
            error_code: Optional application internal error code
            context: Optional error context data
        """
        super().__init__(message, status_code, error_code, context)  


class SessionNotFoundError(SessionError):  
    """Session not found exception.

    Thrown when attempting to access a non-existent session.

    Examples:
        >>> raise SessionNotFoundError("user-123")
        >>> raise SessionNotFoundError("user-123", detail="Session expired")
    """
    def __init__(self, uid: str, detail: Optional[str] = None):  
        """Initialize session not found error.

        Args:
            uid: User or session identifier
            detail: Optional additional details
        """
        self.uid = uid  
        detail_str = f": {detail}" if detail else ""  
        message = f"Session {uid} not found{detail_str}"  
        super().__init__(  
            message=message,   
            status_code=404,   
            error_code="SESSION_NOT_FOUND",  
            context={"uid": uid, "detail": detail}  
        )  


class SessionAlreadyExistsError(SessionError):  
    """Session already exists exception.

    Thrown when attempting to create an already existing session.

    Examples:
        >>> raise SessionAlreadyExistsError("user-123")
    """
    def __init__(self, uid: str):  
        """Initialize session already exists error.

        Args:
            uid: User or session identifier
        """
        self.uid = uid  
        message = f"Session for user {uid} already exists"  
        super().__init__(  
            message=message,   
            status_code=400,   
            error_code="SESSION_ALREADY_EXISTS",  
            context={"uid": uid}  
        )  


class SessionCreationError(SessionError):  
    """Session creation error.  
    
    Thrown when session creation fails for any reason.  
    
    Examples:  
        >>> raise SessionCreationError("user-123", "Insufficient memory")  
        >>> raise SessionCreationError("user-123", "Invalid parameter", context={"param": "timeout"})  
    """  
    def __init__(self, uid: str, detail: str,   
                context: Optional[Dict[str, Any]] = None):  
        """Initialize session creation error.  
        
        Args:  
            uid: User or session identifier  
            detail: Failure reason details  
            context: Optional error context data  
        """  
        self.uid = uid  
        self.detail = detail  
        message = f"Session creation failed for UID {uid}: {detail}"  
        ctx = {"uid": uid, "detail": detail}  
        if context:  
            ctx.update(context)  
        super().__init__(  
            message=message,   
            status_code=400,   
            error_code="SESSION_CREATION_FAILED",  
            context=ctx  
        )  


class SessionExpiredError(SessionError):  
    """Session expired error.  
    
    Thrown when attempting to access an expired session.  
    
    Examples:  
        >>> raise SessionExpiredError("user-123", expired_at=timestamp)  
    """  
    def __init__(self, uid: str, expired_at: Optional[Union[int, str]] = None):  
        """Initialize session expired error.  
        
        Args:  
            uid: User or session identifier  
            expired_at: Session expiration time  
        """  
        self.uid = uid  
        self.expired_at = expired_at  
        message = f"Session {uid} has expired"  
        if expired_at:  
            message += f" at {expired_at}"  
        super().__init__(  
            message=message,   
            status_code=401,   
            error_code="SESSION_EXPIRED",  
            context={"uid": uid, "expired_at": expired_at}  
        )  


#=========================================================
# File related exceptions
#=========================================================

class FileError(paracacheError):  
    """Base class for file operation related errors.

    Represents all errors related to file operations.

    Examples:
        >>> raise FileError("File operation failed")
    """
    def __init__(self, message: str, status_code: int = 400,   
                error_code: Optional[str] = None,   
                context: Optional[Dict[str, Any]] = None):  
        """Initialize file error.

        Args:
            message: Error description
            status_code: HTTP status code (default 400)
            error_code: Optional application internal error code
            context: Optional error context data
        """
        super().__init__(message, status_code, error_code, context)  


class FileNotFoundError(FileError):  
    """File not found exception.

    Thrown when attempting to access a non-existent file.

    Examples:
        >>> raise FileNotFoundError("document.pdf")
        >>> raise FileNotFoundError("image.jpg", search_paths=["/tmp", "/var/data"])
    """
    def __init__(self, filename: str,
                search_paths: Optional[List[str]] = None):
        """Initialize file not found error.

        Args:
            filename: File name or path
            search_paths: List of paths attempted to search
        """
        self.filename = filename  
        self.search_paths = search_paths  
        message = f"File {filename} not found"  
        if search_paths:  
            paths_str = ", ".join(search_paths)  
            message += f" in any of the following locations: {paths_str}"  
        message += ". Perhaps you should use the truly existed files."  
        
        ctx = {"filename": filename}  
        if search_paths:  
            ctx["search_paths"] = search_paths  
            
        super().__init__(  
            message=message,  
            status_code=404,  
            error_code="FILE_NOT_FOUND",  
            context=ctx  
        )  


class FileAccessError(FileError):  
    """File access error.
    
    Thrown when there is no appropriate permission to access the file.
    
    Examples:
        >>> raise FileAccessError("config.json", "Read")
        >>> raise FileAccessError("data.db", "Write", context={"user": "app"})
    """
    def __init__(self, filename: str, operation: str,
                context: Optional[Dict[str, Any]] = None):
        """Initialize file access error.

        Args:
            filename: File name or path
            operation: Operation attempted (e.g., "Read", "Write")
            context: Optional error context data
        """
        self.filename = filename  
        self.operation = operation  
        message = f"Failed to access {operation} file: {filename}"  
        ctx = {"filename": filename, "operation": operation}  
        if context:  
            ctx.update(context)  
        super().__init__(  
            message=message,  
            status_code=403,  
            error_code="FILE_ACCESS_DENIED",  
            context=ctx  
        )  


class FileFormatError(FileError):  
    """File format error.  
    
    Thrown when file format does not meet expectations.  
    
    Examples:  
        >>> raise FileFormatError("document.txt", expected_format="PDF")  
        >>> raise FileFormatError("data.csv", reason="Missing header row")  
    """  
    def __init__(self, filename: str,   
                expected_format: Optional[str] = None,  
                reason: Optional[str] = None):  
        """Initialize file format error.  
        
        Args:  
            filename: File name or path  
            expected_format: Expected file format  
            reason: Specific reason for format error  
        """  
        self.filename = filename  
        self.expected_format = expected_format  
        self.reason = reason  
        
        message = f"Invalid format for file: {filename}"  
        if expected_format:  
            message += f", expected {expected_format} format"  
        if reason:  
            message += f", reason: {reason}"  
            
        ctx = {"filename": filename}  
        if expected_format:  
            ctx["expected_format"] = expected_format  
        if reason:  
            ctx["reason"] = reason  
            
        super().__init__(  
            message=message,  
            status_code=400,  
            error_code="FILE_FORMAT_ERROR",  
            context=ctx  
        )  


#=========================================================
# Remote service related exceptions
#=========================================================

class RemoteServiceError(paracacheError):  
    """Base class for remote service related errors.

    Represents all errors related to remote service calls.

    Examples:
        >>> raise RemoteServiceError("Remote service call failed")
    """
    def __init__(self, message: str, status_code: int = 500,   
                error_code: Optional[str] = None,   
                context: Optional[Dict[str, Any]] = None):  
        """Initialize remote service error.

        Args:
            message: Error description
            status_code: HTTP status code (default 500)
            error_code: Optional application internal error code
            context: Optional error context data
        """
        super().__init__(message, status_code, error_code, context)  


class RemoteServerError(RemoteServiceError):  
    """Remote server error.  
    
    Thrown when remote service returns an error response.  
    
    Examples:  
        >>> raise RemoteServerError(500, "Internal Server Error")  
        >>> raise RemoteServerError(  
        ...     429, "Rate limited",   
        ...     response={"retry_after": 30}  
        ... )  
    """  
    def __init__(self, status_code: int, detail: str,  
                response: Optional[Dict[str, Any]] = None):  
        """Initialize remote server error.  
        
        Args:  
            status_code: HTTP status code returned by remote service  
            detail: Error details  
            response: Optional full response data  
        """  
        self.detail = detail  
        self.response = response  
        message = f"Remote server error: {status_code} - {detail}"  
        ctx = {"remote_status": status_code, "detail": detail}  
        if response:  
            ctx["response"] = response  
        super().__init__(  
            message=message,  
            status_code=status_code,  
            error_code="REMOTE_SERVER_ERROR",  
            context=ctx  
        )  


class RemoteConnectionError(RemoteServiceError):  
    """Remote connection error.  
    
    Thrown when unable to connect to remote service.  
    
    Examples:  
        >>> raise RemoteConnectionError("api.example.com", "Connection timeout")  
        >>> raise RemoteConnectionError(  
        ...     "api.example.com",   
        ...     "DNS resolution failed",  
        ...     retry_after=30  
        ... )  
    """  
    def __init__(self, host: str, reason: str,  
                retry_after: Optional[int] = None):  
        """Initialize remote connection error.  
        
        Args:  
            host: Remote service hostname or URL  
            reason: Connection failure reason  
            retry_after: Suggested retry wait time (seconds)  
        """  
        self.host = host  
        self.reason = reason  
        self.retry_after = retry_after  
        
        message = f"Failed to connect to {host}: {reason}"  
        if retry_after:  
            message += f", retry after {retry_after} seconds"  
            
        ctx = {"host": host, "reason": reason}  
        if retry_after:  
            ctx["retry_after"] = retry_after  
            
        super().__init__(  
            message=message,  
            status_code=503,  
            error_code="REMOTE_CONNECTION_ERROR",  
            context=ctx  
        )  


class RemoteInfoRetrievalError(RemoteServiceError):  
    """Remote info retrieval error.  
    
    Thrown when retrieving info from remote service fails.  
    
    Examples:  
        >>> raise RemoteInfoRetrievalError("https://api.example.com", "Invalid response format")  
    """  
    def __init__(self, server_url: str, detail: str):  
        """Initialize remote info retrieval error.  
        
        Args:  
            server_url: Remote service URL  
            detail: Failure details  
        """  
        self.server_url = server_url  
        self.detail = detail  
        message = f"Failed to retrieve info from server {server_url}: {detail}"  
        super().__init__(  
            message=message,  
            status_code=500,  
            error_code="REMOTE_INFO_RETRIEVAL_ERROR",  
            context={"server_url": server_url, "detail": detail}  
        )  

class RemoteRequestError(RemoteServiceError):  
    """Remote request error.  
    
    Thrown when making a request to remote service fails.  
    
    Examples:  
        >>> raise RemoteRequestError("https://api.example.com", "Request timeout")  
    """  
    def __init__(self, server_url: str, detail: str):  
        """Initialize remote request error.  
        
        Args:  
            server_url: Remote service URL  
            detail: Failure details  
        """  
        self.server_url = server_url  
        self.detail = detail  
        message = f"Failed to make request to server {server_url}: {detail}"  
        super().__init__(  
            message=message,  
            status_code=502,  
            error_code="REMOTE_REQUEST_ERROR",  
            context={"server_url": server_url, "detail": detail}  
        )  

#=========================================================
# Request processing related exceptions
#=========================================================

class RequestError(paracacheError):  
    """Base class for request processing related errors.

    Represents all errors related to request processing.

    Examples:
        >>> raise RequestError("Request processing failed")
    """
    def __init__(self, message: str, status_code: int = 400,   
                error_code: Optional[str] = None,   
                context: Optional[Dict[str, Any]] = None):  
        """Initialize request error.

        Args:
            message: Error description
            status_code: HTTP status code (default 400)
            error_code: Optional application internal error code
            context: Optional error context data
        """
        super().__init__(message, status_code, error_code, context)  


class RequestValidationError(RequestError):
    """Request validation error.

    Thrown when request data fails validation.

    Examples:
        >>> raise RequestValidationError({"name": "Required field"})
        >>> raise RequestValidationError(
        ...     {"age": "Must be a positive integer"},
        ...     location="query"
        ... )
    """
    def __init__(self, errors: Dict[str, str],
                location: str = "body"):
        """Initialize request validation error.

        Args:
            errors: Field error dictionary, key is field name, value is error description
            location: Error location (body, query, path, header, etc.)
        """
        self.errors = errors  
        self.location = location  
        
        if len(errors) == 1:  
            field, msg = next(iter(errors.items()))  
            message = f"Validation error in {location}: {field} - {msg}"  
        else:  
            message = f"Multiple validation errors in {location}"  
            
        super().__init__(  
            message=message,  
            status_code=422,  
            error_code="REQUEST_VALIDATION_ERROR",  
            context={"errors": errors, "location": location}  
        )  


class RequestProcessingError(RequestError):
    """Request processing error.

    Thrown when an error occurs during request processing.

    Examples:
        >>> raise RequestProcessingError("Unable to parse JSON body")
        >>> raise RequestProcessingError(
        ...     "Failed to process CSV file",
        ...     suggestion="Please ensure CSV format is correct"
        ... )
    """
    def __init__(self, detail: str,
                suggestion: Optional[str] = None,
                context: Optional[Dict[str, Any]] = None):
        """Initialize request processing error.

        Args:
            detail: Error details
            suggestion: Optional solution suggestion
            context: Optional error context data
        """
        self.detail = detail  
        self.suggestion = suggestion  
        
        message = f"Request processing error: {detail}"  
        if suggestion:  
            message += f". {suggestion}"  
        else:  
            message += ". Perhaps you should provide the correct input parameters to call the tool."  
            
        ctx = {"detail": detail}  
        if suggestion:  
            ctx["suggestion"] = suggestion  
        if context:  
            ctx.update(context)  
            
        super().__init__(  
            message=message,  
            status_code=400,  
            error_code="REQUEST_PROCESSING_ERROR",  
            context=ctx  
        )  


class RequestTimeoutError(RequestError):
    """Request timeout error.

    Thrown when request processing times out.

    Examples:
        >>> raise RequestTimeoutError(30)
        >>> raise RequestTimeoutError(
        ...     60,
        ...     operation="Image processing",
        ...     suggestion="Reduce image size"
        ... )
    """
    def __init__(self, timeout: int,
                operation: Optional[str] = None,
                suggestion: Optional[str] = None):
        """Initialize request timeout error.

        Args:
            timeout: Timeout duration (seconds)
            operation: Optional operation name
            suggestion: Optional solution suggestion
        """
        self.timeout = timeout  
        self.operation = operation  
        self.suggestion = suggestion  
        
        message = f"Request timed out after {timeout} seconds"  
        if operation:  
            message += f" during {operation}"  
        if suggestion:  
            message += f". {suggestion}"  
            
        ctx = {"timeout": timeout}  
        if operation:  
            ctx["operation"] = operation  
        if suggestion:  
            ctx["suggestion"] = suggestion  
            
        super().__init__(  
            message=message,  
            status_code=408,  
            error_code="REQUEST_TIMEOUT",  
            context=ctx  
        )  


#=========================================================
# General runtime exceptions
#=========================================================

class RuntimeError(paracacheError):  
    """Runtime error.

    Represents general errors that occur during program runtime.

    Examples:
        >>> raise RuntimeError("Memory allocation failed")
        >>> raise RuntimeError("Configuration parsing failed", error_code="CONFIG_ERROR")
    """
    def __init__(self, detail: str,   
                error_code: Optional[str] = None,  
                context: Optional[Dict[str, Any]] = None):  
        """Initialize runtime error.

        Args:
            detail: Error details
            error_code: Optional error code
            context: Optional error context data
        """
        self.detail = detail  
        message = f"Runtime error: {detail}"  
        super().__init__(  
            message=message,  
            status_code=500,  
            error_code=error_code or "RUNTIME_ERROR",  
            context=context or {"detail": detail}  
        )  


class ConfigurationError(RuntimeError):
    """Configuration error.

    Thrown when there is a problem with application configuration.

    Examples:
        >>> raise ConfigurationError("Missing required configuration: DATABASE_URL")
        >>> raise ConfigurationError(
        ...     "Invalid log level: TRACE",
        ...     context={"valid_levels": ["DEBUG", "INFO", "WARNING", "ERROR"]}
        ... )
    """
    def __init__(self, detail: str,
                context: Optional[Dict[str, Any]] = None):
        """Initialize configuration error.

        Args:
            detail: Configuration error details
            context: Optional error context data
        """
        super().__init__(  
            detail=detail,  
            error_code="CONFIGURATION_ERROR",  
            context=context  
        )  


class ValidationError(paracacheError):  
    """Data validation error.

    Thrown when data validation fails.

    Examples:
        >>> raise ValidationError("Invalid email format")
        >>> raise ValidationError(
        ...     "Invalid age value",
        ...     context={"value": -5, "constraint": "must be positive"}
        ... )
    """
    def __init__(self, message: str,   
                context: Optional[Dict[str, Any]] = None):  
        """Initialize validation error.

        Args:
            message: Validation error message
            context: Optional error context data
        """
        super().__init__(  
            message=message,  
            status_code=400,  
            error_code="VALIDATION_ERROR",  
            context=context  
        )  

class ValueError(paracacheError):  
    """Value error.

    Represents that parameter type or value passed to function or operation does not meet expectations.

    Examples:
        >>> raise ValueError("Invalid parameter value")
        >>> raise ValueError("Unsupported configuration option", error_code="INVALID_OPTION")
    """
    def __init__(self, detail: str,  
                 error_code: Optional[str] = None,  
                 context: Optional[Dict[str, Any]] = None):  
        """Initialize value error.

        Args:
            detail: Error details
            error_code: Optional error code
            context: Optional error context data
        """
        self.detail = detail  
        message = f"Value error: {detail}"  
        super().__init__(  
            message=message,  
            status_code=400,  # Usually corresponds to client error
            error_code=error_code or "VALUE_ERROR",  
            context=context or {"detail": detail}  
        )  

#=========================================================
# Permission related exceptions
#=========================================================

class PermissionError(paracacheError):  
    """Permission error.

    Thrown when user does not have permission to perform an operation.

    Examples:
        >>> raise PermissionError("Only administrators can access this resource")
        >>> raise PermissionError(
        ...     "No permission to edit this document",
        ...     context={"user_role": "viewer", "required_role": "editor"}
        ... )
    """
    def __init__(self, message: str,   
                context: Optional[Dict[str, Any]] = None):  
        """Initialize permission error.

        Args:
            message: Permission error message
            context: Optional error context data
        """
        super().__init__(  
            message=message,  
            status_code=403,  
            error_code="PERMISSION_DENIED",  
            context=context  
        )  


class AuthenticationError(paracacheError):  
    """Authentication error.

    Thrown when user authentication fails.

    Examples:
        >>> raise AuthenticationError("Invalid access token")
        >>> raise AuthenticationError(
        ...     "Access token has expired",
        ...     context={"expired_at": "2023-03-01T12:00:00Z"}
        ... )
    """
    def __init__(self, message: str,   
                context: Optional[Dict[str, Any]] = None):  
        """Initialize authentication error.

        Args:
            message: Authentication error message
            context: Optional error context data
        """
        super().__init__(  
            message=message,  
            status_code=401,  
            error_code="AUTHENTICATION_FAILED",  
            context=context  
        )  