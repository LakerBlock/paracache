import time
from paracache.core.config import get_config

# Default timeout in seconds
_default_timeout = get_config("langgraph.executor_node.total_time")

# Current timeout value (uses default if not set)
_current_timeout = None

# Request start time
_start_time = None

def set_start_time() -> None:
    """Set request start time to current time"""
    global _start_time
    _start_time = time.time()

def get_start_time() -> float:
    """Get request start time, returns None if not set"""
    return _start_time

def set_timeout(timeout: float) -> None:
    """Set timeout for current request"""
    global _current_timeout
    _current_timeout = timeout


def get_timeout() -> float:
    """Get current request timeout value, returns default if not set"""
    return _current_timeout if _current_timeout is not None else _default_timeout


def clear_timeout() -> None:
    """Clear current timeout setting (restore to default)"""
    global _current_timeout
    _current_timeout = None


def init_default_timeout(timeout: float) -> None:
    """Initialize default timeout (only once)"""
    global _default_timeout
    _default_timeout = timeout
