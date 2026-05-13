"""
User session management module, using tempfile for temporary resource management.
"""
from pathlib import Path
import shutil
import tempfile  
from typing import Dict, List  

from paracache.core.config import get_config  
from paracache.core.logging import get_logger  
from paracache.core.errors import (  
    SessionError,   
    SessionCreationError,   
    ValidationError  
)  

logger = get_logger(__name__)  

class UserSession:
    """
    User session class, using tempfile for resource management.
    """

    def __init__(self, uid: str):
        """
        Initialize user session.

        Args:
            uid (str): Unique session identifier

        Raises:
            SessionCreationError: Thrown when session creation fails
        """
        self.uid = uid

        try:
            # Use TemporaryDirectory to automatically manage temp directory lifecycle
            self.temp_dir = tempfile.TemporaryDirectory(
                prefix=f'paracache_temp_{uid}_',
            )

            self.result_dir = tempfile.TemporaryDirectory(
                prefix=f'paracache_result_{uid}_',
            )

        except Exception as e:
            logger.error(f"Session directory creation failed: {e}")
            raise SessionCreationError(uid= self.uid, detail= f"Failed to create session directories.", context=e)

        # File mapping and server list
        self.file_map: Dict[str, List[str]] = {}
        self.servers: List[str] = []

    def add_file_url(self, filename: str, url: str):
        """
        Safely add file URL.

        Args:
            filename (str): Filename
            url (str): File URL

        Raises:
            ValidationError: Thrown when URL format or quantity doesn't meet requirements
        """
        max_urls = get_config('user.session.max_file_urls', 10)  
        
        if not url.startswith(("http://", "https://")):  
            raise ValidationError(f"Invalid URL format: {url}")  

        urls = self.file_map.get(filename, [])  
        if len(urls) >= max_urls:  
            raise ValidationError(f"Exceeded maximum URLs for file {filename}")  

        self.file_map.setdefault(filename, []).append(url)  

    def register_server(self, server_url: str):
        """
        Register server URL.

        Args:
            server_url (str): Server URL

        Raises:
            ValidationError: Thrown when server count exceeds limit
        """
        max_servers = get_config('user.session.max_servers', 5)  
        
        if len(self.servers) >= max_servers:  
            raise ValidationError("Maximum number of servers reached")  

        if server_url not in self.servers:  
            self.servers.append(server_url)  

    def get_latest_file_url(self, filename: str) -> str:
        """Get latest server URL for specified filename.

        Get recently added file URL from file mapping. Throw exception if file doesn't exist or no available URL.

        Args:
            filename (str): Filename to get URL for

        Returns:
            str: Latest file server URL

        Raises:
            SessionError: When file doesn't exist or no available URL
            ValidationError: When filename is invalid

        Example:
            >>> session = UserSession('user123')
            >>> session.add_file_url('example.txt', 'http://server.com/file1')
            >>> session.add_file_url('example.txt', 'http://server.com/file2')
            >>> url = session.get_latest_file_url('example.txt')
            >>> print(url)
            'http://server.com/file2'
        """
        # Validate filename validity
        if not filename or not isinstance(filename, str):
            raise ValidationError(f"Invalid filename: {filename}")

        # Get file's URL list
        urls = self.file_map.get(filename, [])

        # Check if available URL exists
        if not urls:
            raise SessionError(f"No URLs found for file: {filename}")

        # Return last added URL (last item in list)
        return urls[-1]

    def get_all_file_urls(self, filename: str) -> List[str]:
        """Get all server URLs for specified filename.

        Return all URL list in file mapping.

        Args:
            filename (str): Filename to get URLs for

        Returns:
            List[str]: All server URL list for the file

        Raises:
            ValidationError: When filename is invalid

        Example:
            >>> session = UserSession('user123')
            >>> session.add_file_url('example.txt', 'http://server1.com/file')
            >>> session.add_file_url('example.txt', 'http://server2.com/file')
            >>> urls = session.get_all_file_urls('example.txt')
            >>> print(urls)
            ['http://server1.com/file', 'http://server2.com/file']
        """
        # Validate filename validity
        if not filename or not isinstance(filename, str):
            raise ValidationError(f"Invalid filename: {filename}")

        # Return all URLs for the file
        return self.file_map.get(filename, [])

    async def move_local_file(self, filename: str) -> Path:
        """
        Move local file to result directory
        1. Define source file path (src) and target file path (dest)
        2. Check if source file exists, throw FileNotFoundError if not exists
        3. Use shutil.move to move file from source path to target path
        4. Return target path
        """
        src = Path(self.temp_dir.name) / filename
        dest = Path(self.result_dir.name) / filename

        if not src.exists():
            raise FileNotFoundError(filename)

        shutil.move(str(src), str(dest))
        return dest

    def cleanup(self):
        """
        Explicitly clean up session resources.

        Raises:
            SessionError: Error occurs when cleaning up resources
        """
        try:
            # TemporaryDirectory will auto cleanup, but manual call can immediately release resources
            if hasattr(self, 'temp_dir'):
                self.temp_dir.cleanup()

            if hasattr(self, 'result_dir'):
                self.result_dir.cleanup()

        except Exception as e:
            logger.error(f"Session resource cleanup failed: {e}")
            raise SessionError(f"Failed to cleanup session resources: {e}")

    def __del__(self):
        """
        Destructor function, ensure resources are cleaned up.
        """
        try:
            self.cleanup()
        except Exception as e:
            logger.error(f"Error during session destruction: {e}")