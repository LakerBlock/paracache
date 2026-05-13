# Global variable to store user UID
_global_user_uid = None  

def set_user_uid(uid: str) -> None:  
    """
    Set global user UID

    Args:
        uid (str): User unique identifier
    """
    global _global_user_uid  
    _global_user_uid = uid  

def get_user_uid() -> str | None:  
    """
    Get current global user UID

    Returns:
        str | None: User UID, returns None if not set
    """
    global _global_user_uid  
    return _global_user_uid  

def clear_user_uid() -> None:  
    """
    Clear global user UID
    """
    global _global_user_uid  
    _global_user_uid = None  