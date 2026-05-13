import asyncio
import os  
import sys  
import json  
import logging  
from typing import Dict, Optional, Any, Callable  
from pathlib import Path  
import time  
import traceback  
import contextlib  
from functools import wraps  

# Define log level mapping
LOG_LEVELS = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
    "critical": logging.CRITICAL
}

# Define default log format
DEFAULT_FORMAT = '%(asctime)s [%(name)s] [%(levelname)s] %(message)s'
DEFAULT_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'  

@contextlib.contextmanager  
def log_context(**kwargs):  
    """Create a log context, adding extra fields to all logs within the context."""
    # Save old context
    old_context = logging.Logger.root.manager.loggerDict.copy()

    # Update context
    logging.Logger.root.manager.loggerDict.update(kwargs)

    try:
        yield
    finally:
        # Restore original context
        logging.Logger.root.manager.loggerDict = old_context

def setup_logging(config_dict: Optional[Dict[str, Any]] = None,
                  log_level: Optional[str] = None,
                  use_json_format: Optional[bool] = None) -> None:
    """
    Explicitly initialize global logging system. Application layer should call this first at entry point.
    """
    if config_dict:
        logging.config.dictConfig(config_dict)
        return

    level_name = log_level or "info"
    level = LOG_LEVELS.get(level_name.lower(), logging.INFO)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()          # Remove old handlers
    root_logger.setLevel(level)

    formatter = logging.Formatter(DEFAULT_FORMAT, DEFAULT_DATE_FORMAT)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    
def get_logger(name: str) -> logging.Logger:
    """
    Recommended way to get logger within the library. 
    Automatically add NullHandler to avoid "no handler" warnings, but do not do any configuration.
    """
    logger = logging.getLogger(name)
    if not logger.handlers and not logger.propagate:
        logger.addHandler(logging.NullHandler())
    return logger


def log_execution_time(logger=None, level=logging.INFO):  
    """Decorator: Record function execution time.

    Args:
        logger: Logger to use, defaults to function module's logger
        level: Log level to use, defaults to INFO
    """
    def decorator(func):  
        # Get appropriate logger
        nonlocal logger  
        if logger is None:  
            logger = logging.getLogger(func.__module__)  
        
        @wraps(func)  
        async def async_wrapper(*args, **kwargs):  
            start_time = time.time()  
            try:  
                return await func(*args, **kwargs)  
            finally:  
                elapsed = time.time() - start_time  
                logger.log(level, f"Execution Time Logger: Function '{func.__name__}' executed in {elapsed:.3f} seconds")  

        @wraps(func)  
        def sync_wrapper(*args, **kwargs):  
            start_time = time.time()  
            try:  
                return func(*args, **kwargs)  
            finally:  
                elapsed = time.time() - start_time  
                logger.log(level, f"Execution Time Logger: Function '{func.__name__}' executed in {elapsed:.3f} seconds")  

        # Return appropriate wrapper based on original function type
        if asyncio.iscoroutinefunction(func):  
            return async_wrapper  
        return sync_wrapper  

    return decorator  

def log_exceptions(logger=None, level=logging.ERROR, reraise=True):  
    """Decorator: Record exceptions thrown by functions.

    Decorates functions to catch and log any thrown exceptions.
    Can choose to re-raise exceptions or swallow exceptions.

    Args:
        logger: Logger to use, defaults to function module's logger
        level: Log level to use, defaults to ERROR
        reraise: Whether to re-raise caught exceptions, defaults to True

    Returns:
        Callable: Decorated function

    Examples:
        Basic usage:
        >>> @log_exceptions()
        ... def process_data(data):
        ...     return data["missing_key"]

        For silent errors:
        >>> @log_exceptions(reraise=False)
        ... def try_operation():
        ...     risky_operation()
    """
    def decorator(func):  
        # Get appropriate logger
        nonlocal logger  
        if logger is None:  
            logger = get_logger(func.__module__)  

        @wraps(func)  
        async def async_wrapper(*args, **kwargs):  
            try:  
                return await func(*args, **kwargs)  
            except Exception as e:  
                logger.log(level, f"Exception in {func.__name__}: {str(e)}")  
                logger.log(level, traceback.format_exc())  
                if reraise:  
                    raise  

        @wraps(func)  
        def sync_wrapper(*args, **kwargs):  
            try:  
                return func(*args, **kwargs)  
            except Exception as e:  
                logger.log(level, f"Exception in {func.__name__}: {str(e)}")  
                logger.log(level, traceback.format_exc())  
                if reraise:  
                    raise  

        # Return appropriate wrapper based on original function type
        if asyncio.iscoroutinefunction(func):  
            return async_wrapper  
        return sync_wrapper  

    return decorator  

# Pre-configured root logger for application-level logging
root_logger = get_logger("paracache")

# Ensure logging system is initialized when module is imported
_logging_initialized = False

def ensure_logging_initialized():  
    global _logging_initialized  
    if not _logging_initialized:  
        setup_logging()  
        _logging_initialized = True  