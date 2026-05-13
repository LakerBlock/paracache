import asyncio
from collections import defaultdict
import copy
import io
import json
import os
import re
import time
import urllib
import uuid
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

import aiofiles
import httpx
import rarfile
from fastapi import UploadFile

from paracache.core.config import get_config
from paracache.core.errors import (FileAccessError, FileNotFoundError,
                                   RemoteConnectionError,
                                   RemoteInfoRetrievalError,
                                   RemoteRequestError, RemoteServerError,
                                   RequestProcessingError,
                                   RequestValidationError, RuntimeError,
                                   SessionAlreadyExistsError,
                                   SessionCreationError, SessionNotFoundError,
                                   ValueError)
from paracache.core.logging import get_logger

from .pod_finder import PodFinder
from .service_finder import get_preferred_service_ip
from .user_session import UserSession

logger = get_logger(__name__)

# API configuration key names
API_CONFIG_KEY_DIRECT = "direct_apis"      # Direct mode: direct service access
API_CONFIG_KEY_POD = "pod_apis"        # Pod mode: access through router


class UserBackend:

    def __init__(self, base_url: str, api_mode: str = "auto"):
        """
        User backend class
        1. Initialize a UserBackend class instance, passing in base URL (base_url)
        2. Initialize an empty dictionary (sessions) to store user sessions
        3. Select API configuration mode based on api_mode

        Args:
            base_url: Base URL
            api_mode: API mode ("auto", "direct", "pod")
                - "auto": Auto select (prefer pod mode, fallback to direct mode)
                - "direct": Force use direct mode (direct service access)
                - "pod": Force use pod mode (access through router)
        """
        self.base_url = base_url
        self.sessions: Dict[str, UserSession] = {}

        # Select API configuration
        self.api_config, self.api_mode = self._select_api_config(api_mode)

        if self.api_config is None:
            raise RuntimeError(f"User backend get API config failed. No valid configuration found.")

        logger.info(f"UserBackend initialized with API mode: {self.api_mode}")

        # Improved lock mechanism for better concurrency performance
        self._file_locks: dict[tuple[str, str], asyncio.Lock] = defaultdict(asyncio.Lock)
        self._session_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)



        # Shared HTTP client for improved connection reuse efficiency
        self._http_client: Optional[httpx.AsyncClient] = None
        self._client_lock = asyncio.Lock()

    def _select_api_config(self, api_mode: str) -> tuple[Optional[Dict], str]:
        """
        Select API configuration mode

        Args:
            api_mode: Requested API mode

        Returns:
            tuple: (api_config, actual_mode)
        """
        if api_mode == "direct":
            # Force use direct mode
            config = get_config(API_CONFIG_KEY_DIRECT, None)
            if config is not None:
                logger.info("Using DIRECT mode: APIs will be accessed directly")
                return config, "direct"
            else:
                logger.error("Direct mode requested but no 'apis' configuration found")
                return None, "direct"

        elif api_mode == "pod":
            # Force use pod mode
            config = get_config(API_CONFIG_KEY_POD, None)
            if config is not None:
                logger.info("Using POD mode: APIs will be accessed through router")
                return config, "pod"
            else:
                logger.error("Pod mode requested but no '_apis' configuration found")
                return None, "pod"

        else:  # api_mode == "auto"
            # Auto select: prefer pod mode, fallback to direct mode
            pod_config = get_config(API_CONFIG_KEY_POD, None)
            if pod_config is not None:
                logger.info("AUTO mode: Using POD mode (APIs through router)")
                return pod_config, "pod"

            direct_config = get_config(API_CONFIG_KEY_DIRECT, None)
            if direct_config is not None:
                logger.info("AUTO mode: Using DIRECT mode (direct API access)")
                return direct_config, "direct"

            logger.error("AUTO mode: No valid API configuration found")
            return None, "auto"

    async def _get_http_client(self) -> httpx.AsyncClient:
        """Get shared HTTP client instance"""
        if self._http_client is None or self._http_client.is_closed:
            async with self._client_lock:
                if self._http_client is None or self._http_client.is_closed:
                    # Configure connection pool to improve concurrency performance
                    limits = httpx.Limits(max_keepalive_connections=20, max_connections=100)
                    # Set default base timeout, specific requests can override
                    default_timeout = httpx.Timeout(
                        connect=30.0,    # Connection timeout
                        read=60.0,       # Read timeout (default shorter)
                        write=30.0,      # Write timeout
                        pool=10.0        # Connection pool acquisition timeout
                    )
                    self._http_client = httpx.AsyncClient(limits=limits, timeout=default_timeout)
        return self._http_client

    def _get_request_timeout(self, request_type: str = "default") -> httpx.Timeout:
        """Get appropriate timeout configuration based on request type, uniformly use backend.user.timeout"""
        # Uniformly use backend.user.timeout configuration
        base_timeout = get_config("backend.user.timeout", 300)

        if request_type == "pod":
            # Pod requests use unified timeout configuration
            return httpx.Timeout(
                connect=30.0,
                read=base_timeout,
                write=30.0,
                pool=10.0
            )
        elif request_type == "direct":
            # Direct request timeout configuration
            return httpx.Timeout(
                connect=base_timeout,
                read=base_timeout,
                write=base_timeout,  # File upload may need longer write time
                pool=10.0
            )
        elif request_type == "file_download":
            # File download timeout configuration, use slightly longer read time
            return httpx.Timeout(
                connect=30.0,
                read=base_timeout,  # At least 120 seconds, or use configured longer time
                write=base_timeout,
                pool=10.0
            )
        else:
            # Default timeout configuration, use shorter read time
            return httpx.Timeout(
                connect=30.0,
                read=min(base_timeout, 60),  # Maximum 60 seconds, or use configured shorter time
                write=30.0,
                pool=10.0
            )

    async def close(self):
        """Clean up resources"""
        if self._http_client and not self._http_client.is_closed:
            await self._http_client.aclose()

    async def _async_write_file(self, filepath: Path, content: bytes):
        """Helper method for asynchronous file writing"""
        async with aiofiles.open(filepath, "wb") as f:
            await f.write(content)

    async def _simulate_transfer_delay(self, file_size_bytes: int):
        """
        Simulate user transfer delay

        Args:
            file_size_bytes: File size (bytes)
        """
        config = get_config()
        simulation_config = config.get("simulation", {})

        # Check if transfer simulation is enabled
        if not simulation_config.get("enable_transfer_simulation", False):
            return

        # Get bandwidth setting (Mbps)
        bandwidth_mbps = simulation_config.get("bandwidth_mbps", 10.0)

        # Calculate transfer time: file size(bytes) / (bandwidth(Mbps) * 1024 * 1024 )
        # Conversion: Mbps -> bytes/second
        bandwidth_bytes_per_second = bandwidth_mbps * 1024 * 1024 
        transfer_time_seconds = file_size_bytes / bandwidth_bytes_per_second

        if transfer_time_seconds > 0:
            logger.debug(f"Simulating transfer delay: {file_size_bytes} bytes at {bandwidth_mbps} Mbps = {transfer_time_seconds:.2f}s")
            await asyncio.sleep(transfer_time_seconds)

    def has_session(self, uid: str) -> bool:
        """
        Check if session exists for specified user ID
        1. Check if uid exists in sessions dictionary
        2. Return check result
        """
        return uid in self.sessions

    def _get_session(self, uid: str) -> UserSession:
        """  
        Get session for specified user ID
        1. Try to get session from sessions dictionary
        2. If session found, return that session
        3. If not found, throw SessionNotFoundError exception
        """
        if session := self.sessions.get(uid):
            return session
        raise SessionNotFoundError(uid)

    async def get_session_info(self, uid: str) -> Dict[str, Any]:
        """  
        Asynchronously get detailed session information for specified user ID
        1. Call _get_session method to get session instance
        2. Try to read file list in temporary directory, catch possible exceptions
        3. Try to read file list in result directory, catch possible exceptions
        4. Return a dictionary including base URL, user ID, file mapping, temporary and result directory paths and file lists, server list and configuration
        """
        session = self._get_session(uid)
        # Get file list in directory
        try:
            temp_files = os.listdir(session.temp_dir.name)
        except Exception as e:
            temp_files = f"Error reading temp_dir: {str(e)}"

        try:
            result_files = os.listdir(session.result_dir.name)
        except Exception as e:
            result_files = f"Error reading result_dir: {str(e)}"

        return {
            "base_url": self.base_url,
            "uid": session.uid,
            "file_map": session.file_map,
            "temp_dir": session.temp_dir.name,  # Temporary directory path
            "result_dir": session.result_dir.name,  # Result directory path
            "temp_files": temp_files,  # File list in temporary directory
            "result_files": result_files,  # File list in result directory
            "servers": session.servers,
        }

    async def get_all_user_info(self) -> List[Dict[str, Any]]:
        """  
        Get detailed information for all local user sessions
        1. Iterate through all user IDs in sessions dictionary, call get_session_info method sequentially
        2. Return list containing all user session information
        """
        return [await self.get_session_info(uid) for uid in self.sessions]

    # region Get cluster info
    
    async def get_cluster_info(self) -> Dict[str, Any]:  
        """  
        Get cluster information
        1. Call get_all_user_info method to get local user session information
        2. Extract unique server URLs from servers list of all sessions, remove current base URL
        3. Send asynchronous requests to each unique server URL to call /server_all_info interface for detailed information
        4. Collect and merge local information with remote server information, return dictionary containing user session information and server information
        """
        local_info = await self.get_all_user_info()  
        unique_servers = await self._get_unique_servers()  
        remote_infos = []  

        if unique_servers:  
            remote_infos = await self._fetch_remote_infos(unique_servers)  

        return {  
            "user_session_info": local_info,  
            "servers_info": remote_infos,  
        }  

    async def _get_unique_servers(self) -> Set[str]:  
        """
        Get unique server URLs, remove current base URL
        """
        return {  
            server for session in self.sessions.values() for server in session.servers  
        }.difference({self.base_url})  

    async def _fetch_remote_infos(self, unique_servers: Set[str]) -> List[Dict[str, Any]]:
        """
        Batch retrieve remote server information
        """
        # Use shared HTTP client
        client = await self._get_http_client()
        tasks = [self._get_remote_info(client, f"{server_url}/server_all_info") for server_url in unique_servers]
        remote_results = await asyncio.gather(*tasks, return_exceptions=True)

        remote_infos = []
        for server_url, res in zip(unique_servers, remote_results):
            if isinstance(res, Exception):
                logger.error("Error retrieving remote info from %s: %s", server_url, res)
                # Here you can choose to throw exception or return specific error information
                remote_infos.append({"server_url": server_url, "error": str(res)})  # Record error information in results
            else:
                if isinstance(res, dict):  # Ensure returned content is dictionary type
                    remote_infos.append(res)
                else:
                    logger.warning(f"Unexpected response type from {server_url}: {type(res)}")
                    remote_infos.append({"server_url": server_url, "error": "Unexpected response type"})

        logger.debug(f"remote_infos: {remote_infos}")
        return remote_infos

    async def _get_remote_info(self, client: httpx.AsyncClient, url: str) -> Dict[str, Any]:  
        """
        Get information from remote server
        1. Use httpx.AsyncClient to send GET request to specified URL
        2. Check response status, throw exception if request fails
        3. Return JSON content of response
        """
        try:
            resp = await client.get(url, timeout=self._get_request_timeout("default"))
            resp.raise_for_status()  # If response status code is 4xx or 5xx, will throw httpx.HTTPStatusError
            return resp.json()  # This should return dictionary
        except httpx.HTTPStatusError as e:  
            raise RemoteServerError(e.response.status_code, f"Error: {e}") from e  
        except Exception as e:  
            raise RemoteInfoRetrievalError(url, str(e))   
    
    # endregion

    async def create_session(self) -> str:
        """
        Create and return new session ID
        1. Generate a unique session ID (uid)
        2. Use lock mechanism to ensure thread-safe session creation
        3. If UID is not duplicated, create new UserSession instance and add to sessions dictionary
        4. If exception occurs during session creation, clean up allocated resources and throw SessionCreationError
        """
        uid = str(uuid.uuid4())

        # Use session-level lock to ensure concurrency safety
        async with self._session_locks[uid]:
            # Double check to prevent other coroutines from creating same session while waiting for lock
            if uid in self.sessions:
                raise SessionAlreadyExistsError(uid)

            try:
                # Create session
                self.sessions[uid] = UserSession(uid)
                logger.info(f"Session created successfully: uid={uid}")
                return uid
            except Exception as e:
                # If exception occurs during session creation, ensure resources are cleaned up
                if uid in self.sessions:
                    del self.sessions[uid]
                logger.error(f"Session creation failed: uid={uid}, error={str(e)}")
                raise SessionCreationError(uid, str(e))

    async def register_server(self, uid: str, server_url: str):
        """  
        Register specified server to user session
        1. Get corresponding UID user session from sessions dictionary
        2. If session doesn't exist, throw SessionNotFoundError
        3. Add server URL to session's servers list
        """
        session = self.sessions.get(uid)
        if not session:
            raise SessionNotFoundError(uid)
        session.servers.append(server_url)

    async def receive_file(self, uid: str, file: UploadFile = None, filename: str = None, content: bytes = None):
        """Universal method for file storage, supporting multiple file receiving methods.

        Provides flexible file storage interface, supporting various combinations of direct file objects, filenames and content.
        Supports the following use cases:
        1. Direct file object input (FastAPI file upload)
        2. Input filename and file content (other scenarios)

        Fix race conditions: Use file locks to ensure atomic writes, avoiding access during file writing

        Args:
            uid (str): Unique identifier for user session
            file (UploadFile, optional): FastAPI file upload object
            filename (str, optional): Filename
            content (bytes, optional): File content

        Returns:
            str: File path after storage

        Raises:
            ValueError: When filename or content is invalid
            RuntimeError: Errors during file storage process
            SessionNotFoundError: When user session doesn't exist

        Example:
            # Scenario 1: FastAPI file upload
            >>> await backend.receive_file(uid='user123', file=uploaded_file)

            # Scenario 2: Direct input of filename and content
            >>> await backend.receive_file(uid='user123', filename='example.txt', content=b'file content')
        """
        try:
            # Scenario 1: Use file object
            if file is not None:
                content = await file.read()
                filename = file.filename
                filename = os.path.basename(filename)  # Keep only filename part

            # Parameter validity check
            if not filename:
                raise ValueError("Filename is required")
            if not content:
                raise ValueError("File content is required")

            # Ensure session exists
            session = self._get_session(uid)

            # Use file lock to ensure atomic write
            lock_key = (uid, filename)
            file_lock = self._file_locks[lock_key]

            async with file_lock:
                try:
                    logger.info(f"Writing file {filename} for user {uid} (size: {len(content)} bytes)")

                    # Simulate file transfer delay to local (new files to local in Direct requests)
                    await self._simulate_transfer_delay(len(content))

                    # Build complete file path
                    filepath = Path(session.temp_dir.name) / filename

                    # Use asynchronous file I/O to write content, avoid blocking event loop
                    async with aiofiles.open(filepath, "wb") as f:
                        await f.write(content)
                        await f.flush()  # Ensure data is flushed to disk

                    # Verify file integrity
                    if not filepath.exists():
                        raise RuntimeError("File disappeared after write")

                    actual_size = filepath.stat().st_size
                    if actual_size != len(content):
                        raise RuntimeError(f"File size mismatch: expected {len(content)}, got {actual_size}")

                    # Verify file readability
                    async with aiofiles.open(filepath, "rb") as f:
                        test_read = await f.read(min(1024, len(content)))
                        if not test_read:
                            raise RuntimeError("File not readable after write")

                    logger.info(f"File {filename} successfully written and verified for user {uid}")

                    # Brief delay to ensure file system is fully synchronized
                    await asyncio.sleep(0.01)

                    # Now safely update file mapping
                    await self.update_file_map_safe(uid, filename, self.base_url)

                    return str(filepath)

                except Exception as e:
                    logger.error(f"Failed to write file {filename} for user {uid}: {e}")

                    # Clean up possibly incomplete files
                    filepath = Path(session.temp_dir.name) / filename
                    if filepath.exists():
                        try:
                            filepath.unlink()
                            logger.info(f"Cleaned up incomplete file {filename}")
                        except Exception as cleanup_error:
                            logger.error(f"Failed to cleanup incomplete file: {cleanup_error}")

                    raise RuntimeError(f"Failed to save file {filename} for user {uid}: {str(e)}")

        except SessionNotFoundError as e:
            raise RuntimeError(f"Session not found for UID {uid}: {e}")
        except Exception as e:
            raise RuntimeError(f"Failed to store file {filename or 'unknown'}: {str(e)}")

    async def update_file_map_safe(self, uid: str, filename: str, source_url: str, max_retries: int = 3):
        """
        Safe file mapping update with retry mechanism
        Optimized version: reduce retry delay, improve concurrency performance
        """
        logger.debug(f"Updating file map for {filename} (with retries)")

        for attempt in range(max_retries):
            try:
                await self.update_file_map(uid, filename, source_url)
                logger.debug(f"File map updated successfully for {filename}")
                return

            except Exception as e:
                logger.warning(f"File map update attempt {attempt + 1}/{max_retries} failed: {e}")

                if attempt == max_retries - 1:
                    logger.warning(f"File map update failed after {max_retries} attempts for {filename}")
                    # Don't throw exception because file has been successfully saved
                    # But record error for subsequent processing
                else:
                    # Reduce backoff time, improve concurrency performance
                    wait_time = 0.05 * (1.5 ** attempt)  # Shorter backoff time: 0.05s, 0.075s, 0.1125s
                    await asyncio.sleep(wait_time)

    async def get_server_url(self, uid: str, filename: str) -> str:
        """  
        Get server URL where specified user's file is located
        1. Get corresponding UID user session from sessions dictionary
        2. If session doesn't exist, throw SessionNotFoundError
        3. Call session's get_latest_file_url method to get latest server URL for specified filename and return
        """
        session = self.sessions.get(uid)
        if not session:
            raise SessionNotFoundError(uid)
        return session.get_latest_file_url(filename)

    async def get_file_path(self, uid: str, filename: str) -> Path:
        """  
        Get file path based on uid and filename
        1. Get corresponding UID user session from sessions dictionary
        2. If session doesn't exist, throw SessionNotFoundError
        3. Calculate file path and check if file exists, if not exists, throw FileNotFoundError
        4. Return file path
        """
        session = self.sessions.get(uid)
        if not session:
            raise SessionNotFoundError(uid)

        # Calculate file path
        file_path = Path(session.temp_dir.name) / filename
        if not file_path.exists():
            raise FileNotFoundError(filename)

        return file_path

    async def serve_file_safe(self, uid: str, filename: str) -> Path:
        """
        Safe file service, simplified version
        Directly check if file exists and return path
        """
        logger.info(f"Serve file request: uid={uid}, filename={filename}")
        session = self._get_session(uid)
        filepath = Path(session.temp_dir.name) / filename

        # Check if file exists
        if not filepath.exists():
            logger.error(f"File {filename} not found for user {uid}")

            # List directory contents for debugging
            try:
                files_in_dir = list(Path(session.temp_dir.name).iterdir())
                logger.error(f"Files in temp_dir: {[f.name for f in files_in_dir]}")
            except Exception as e:
                logger.error(f"Error listing temp_dir: {e}")

            raise FileNotFoundError(f"File {filename} not found")

        # Verify file integrity
        try:
            file_size = filepath.stat().st_size
            if file_size == 0:
                logger.error(f"File {filename} is empty")
                raise RuntimeError(f"File {filename} is empty")

            logger.info(f"Serving file {filename} for user {uid}, size: {file_size}")

            # Simulate transfer delay for providing files to other servers
            await self._simulate_transfer_delay(file_size)

            return filepath

        except Exception as e:
            logger.error(f"Error accessing file {filename}: {e}")
            raise RuntimeError(f"Error accessing file {filename}: {e}")



    async def update_file_map(self, uid: str, filename: str, source_url: str):
        """  
        Update file mapping for specified user
        1. Get corresponding UID user session from sessions dictionary
        2. If session doesn't exist, throw SessionNotFoundError
        3. Call add_file_url method to add source_url to file's URL list
        4. Return update success message
        """
        session = self.sessions.get(uid)  
        if not session:  
            raise SessionNotFoundError(uid)  

        try:  
            session.add_file_url(filename, source_url)  
            logger.debug(f"Current file map info: {session.file_map}")
            return {
                "status": "success",
                "message": f"File map updated successfully for file {filename}."
            }
        except Exception as e:  
            raise RuntimeError(f"Error updating file map for {filename}: {str(e)}")  
    
    # region Get Result File
    
    def _is_local_file(self, session: UserSession, filename: str) -> bool:
        """
        Determine if file is a local file
        1. Get URL list for specified filename from current user session's file mapping
        2. Check if current base_url is in that list
        3. If contains, return True indicating the file is local; otherwise return False
        """
        urls = session.file_map.get(filename, [])
        return self.base_url in urls

    def _get_remote_url(self, session: UserSession, filename: str) -> Optional[str]:
        """
        Get remote URL
        1. Get URL list for specified filename from user session's file mapping
        2. Return latest URL in list, if list is empty, return None
        """
        urls = session.file_map.get(filename, [])
        return urls[-1] if urls else None

    async def _download_file(
        self, session: UserSession, url: str, filename: str
    ) -> Path:
        """
        Download remote file
        1. Use httpx.AsyncClient to send GET request to download file for specified user session
        2. Check response status code, if not 200 then throw FileNotFoundError
        3. Build target path for file in result directory
        4. Use aiofiles to asynchronously open file and write downloaded content
        5. Return downloaded file path
        """
        # Use shared HTTP client
        client = await self._get_http_client()
        response = await client.get(
            f"{url}/files/{session.uid}/{filename}",
            timeout=self._get_request_timeout("file_download")
        )
        if response.status_code != 200:
            raise FileNotFoundError(filename)

        dest_path = Path(session.result_dir.name) / filename
        async with aiofiles.open(dest_path, "wb") as f:
            await f.write(response.content)

        return dest_path

    async def get_result_file(self, uid: str, filename: str) -> Path:
        """
        Core file retrieval logic
        1. Get corresponding session instance based on user ID
        2. Check if specified filename is in session's file mapping, if not then throw FileNotFoundError
        3. If file is local file, log and move file to user's result directory, then return file path
        4. If file is remote file, get its latest remote URL and log, then download file and return path
        5. If file is neither local nor remote file, throw FileNotFoundError
        """
        session = self._get_session(uid)

        if filename not in session.file_map:
            raise FileNotFoundError(filename)

        # Local file processing
        if self._is_local_file(session, filename):
            logger.info(f"Result file {filename} is alrealy on the user server.")
            file_path = await session.move_local_file(filename)
            # Local file already exists, no transfer delay needed
            return file_path

        # Remote file processing
        if target_url := self._get_remote_url(session, filename):
            logger.info(
                f"Trying to get result file {filename} from server {target_url}."
            )
            file_path = await self._download_file(session, target_url, filename)
            # Simulate transfer delay for getting files from remote server
            if file_path.exists():
                file_size = file_path.stat().st_size
                await self._simulate_transfer_delay(file_size)
            return file_path

        raise FileNotFoundError(filename)

    async def prepare_zip_files(self, uid: str, filenames: List[str]) -> Path:
        """
        Prepare ZIP package files
        1. Get user session based on user ID
        2. Collect valid files existing in result directory, filter out non-existent files
        3. If no valid files to package, throw FileNotFoundError
        4. Use zipfile library to create a ZIP file and package valid files, return ZIP file path
        """
        session = self._get_session(uid)
        result_dir = Path(session.result_dir.name)

        # Collect valid files
        valid_files = [f for f in filenames if (result_dir / f).exists()]
        missing_files = [f for f in filenames if not (result_dir / f).exists()]
        if not valid_files:
            raise FileNotFoundError(filename = f"{', '.join(missing_files)}")

        # Create ZIP package
        zip_path = result_dir / f"{uid}_results.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            for file in valid_files:
                zipf.write(result_dir / file, arcname=file)

        # # Simulate ZIP file transfer delay
        # if zip_path.exists():
        #     zip_size = zip_path.stat().st_size
        #     await self._simulate_transfer_delay(zip_size)

        return zip_path
    
    # endregion

    # region tool invoke: Version 25.3.24

    async def tool_invoke(self, uid: str, tool_name: str, params: Dict[str, Any]):  
        """
        Core method for unified tool invocation processing

        Args:
            uid (str): User session identifier
            tool_name (str): Tool name
            params (Dict[str, Any]): Invocation parameters

        Returns:
            Dict[str, Any]: Standardized tool invocation result

        Raises:
            Various custom exceptions, such as tool not found, session errors, etc.
        """
        # Record invocation start log with detailed input parameter information
        logger.info(f"Tool invoke started: uid={uid}, tool_name={tool_name}")
        logger.debug(f"Tool invoke params: {json.dumps(params, ensure_ascii=False)}")

        try:
            # Get session and tool configuration
            start_time = time.time()
            # session = self._get_session(uid)
            logger.debug(f"Session retrieved for uid={uid}")

            # Record tool configuration lookup process
            tool_config = await self.find_api_config(api_config=self.api_config,api_name=tool_name) 
            if not tool_config:  
                logger.warning(f"Tool not found: tool_name={tool_name}")  
                raise RuntimeError(  
                    detail=f"Tool {tool_name} not found",  
                )  

            logger.info(f"Tool configuration found: tool_name={tool_name}, type={tool_config.get('type', 'unknown')}")  

            # Choose processing method based on tool type
            if tool_config["type"] == "pod":
                logger.debug(f"Preparing to handle pod request for tool: {tool_name}")
                result = await self._handle_pod_request(uid, tool_config, params)
            else:
                logger.debug(f"Preparing to handle direct request for tool: {tool_name}")
                result = await self._handle_direct_request(uid, tool_config,  params)

            # Record invocation duration
            end_time = time.time()
            logger.info(f"Tool invoke completed: tool_name={tool_name}, duration={end_time - start_time:.2f}s")

            return result

        except Exception as e:
            # Detailed error logging
            logger.error(f"Tool invoke failed: uid={uid}, tool_name={tool_name}, error={str(e)}", exc_info=True)
            raise

    async def find_api_config(self, api_config: dict, api_name: str) -> dict:  
        """Recursively search for API configuration.

        Search in multi-level nested configuration dictionary based on provided API name.

        Args:
            api_config (dict): Dictionary containing all API configurations.
            api_name (str): API name to search for.

        Returns:
            dict: Return matching API configuration, return empty dictionary if not found.

        Example:
            >>> config = find_api_config(api_config, "rotate_pdf")
            >>> print(config)
            {'endpoint': '/api/v1/general/rotate-pdf', 'method': 'POST'}
        """
        
        # Helper recursive function
        def recursive_search(current_dict: dict) -> dict:
            # Iterate through each key-value pair in dictionary
            for key, value in current_dict.items():
                # If matching API name is found, return that configuration
                if key == api_name and isinstance(value, dict):
                    return value
                # If current value is dictionary, perform recursive search
                if isinstance(value, dict):
                    found = recursive_search(value)
                    if found:  # If matching result found in sub-dictionary, return it
                        return found
            return {}

        return recursive_search(api_config) 

    async def _handle_pod_request(self, uid: str, tool_config: Dict[str, Any], params: Dict[str, Any]):  
        """Handle pod type tool invocation"""
        logger.info(f"Starting pod request: app={tool_config.get('app')}")  
        
        try:  
            # # Detailed Pod search process logs
            # start_time = time.time()
            # podfinder = PodFinder()
            # logger.debug("PodFinder initialized")

            # # Record Pod search details
            # pod = await podfinder.run_pod_finder(tool_config["app"])
            # find_pod_duration = time.time() - start_time
            # logger.info(f"Pod finding completed: duration={find_pod_duration:.2f}s")

            # if not pod:
            #     logger.warning(f"No appropriate pod found for app: {tool_config['app']}")
            #     raise RemoteServerError(
            #         status_code=500,
            #         detail=f"No appropriate pod found for app {tool_config['app']}",
            #     )

            # # Detailed recording of Pod and server information
            # for pod_name, pod_data in pod.items():
            #     server_info = pod_data.get('server_info', {})
            #     server_url = server_info.get("server_url", "")
            #     pod_ip = pod_data['pod_info'].get("pod_ip", "")  # Assuming pod_ip should come from pod_info
            #     pod_port = pod_data['pod_info']['labels'].get("label_port", "")
            #     break

            # logger.debug(f"Pod details: server_ip={server_ip}, pod_ip={pod_ip}, pod_port={pod_port}")  

            service_ip = await get_preferred_service_ip(service_name = tool_config["app"])
            logger.debug(f'Found service ip {service_ip}.')

            # if not server_url:  
            #     logger.warning(f"No server url found for app: {tool_config['app']}")  
            #     raise RemoteServerError(
            #         status_code=500,  
            #         detail=f"No appropriate pod found for app {tool_config['app']}",  
            #     )  

            # Prepare request parameters log
            request_params = {  
                "user_url": self.base_url,  
                "uid": uid,  
                "tool_endpoint": tool_config['endpoint'],
                "method": tool_config["method"],  
            }  
            logger.debug(f"Request parameters: {json.dumps(request_params, ensure_ascii=False)}")  

            # Use shared HTTP client to improve connection reuse efficiency
            client = await self._get_http_client()
            try:
                # Record request start time
                request_start_time = time.time()

                response = await client.post(
                    url=f"http://{service_ip}:{get_config('url.router.port',"8558")}/tool_api",
                    params=request_params,
                    json=params,
                    timeout=self._get_request_timeout("pod")
                )

                # Record request duration
                request_duration = time.time() - request_start_time
                logger.info(f"Pod request completed: service ip={service_ip}, duration={request_duration:.2f}s")

                # Check response status code
                if response.status_code != 200:
                    logger.warning(f"Pod request failed: status_code={response.status_code}")
                    logger.debug(f"The server backend response content : {response.json()}")
                    error_json = response.json()
                    # Only add error message when message exists
                    error_details = {
                        'host': service_ip,
                        'reason': f"Tool API request failed. "
                    }

                    if 'message' in error_json:
                        error_details['reason'] += f"Error message: {error_json['message']}"
                    raise RemoteConnectionError(**error_details)

                # Record response details
                response_data = response.json()
                logger.debug(f"Response received: {json.dumps(response_data, ensure_ascii=False)}")

                return response_data

            except httpx.RequestError as e:
                logger.error(f"Pod request error: service ip={service_ip}, error={str(e)}", exc_info=True)
                raise RemoteConnectionError(
                    host=service_ip,
                    reason=f"Error when requesting pod, {str(e)}"
                )

        except Exception as e:  
            logger.error(f"Pod request error: {str(e)}", exc_info=True)  
            raise   

    async def _handle_direct_request(self, uid: str, tool_config: Dict[str, Any], params: Dict[str, Any]):  
        """Handle direct tool invocation requests.

        Handle file parameter preparation and request sending logic for tool invocation. Ensure file parameters are correctly parsed and processed.

        Args:
            session: User session object
            tool_config (Dict[str, Any]): Tool configuration information
            uid (str): User unique identifier
            params (Dict[str, Any]): Request parameters

        Returns:
            Dict[str, Any]: Tool invocation response result

        Raises:
            RequestValidationError: File parameter validation failed
            FileAccessError: File access exception
            RemoteRequestError: Remote request processing error
        """
        # Record method invocation start
        logger.info(f"Starting direct request processing for uid={uid}")
        logger.debug(f"Initial params: {json.dumps(params, ensure_ascii=False)}")
        FILE_KEY_NAME = get_config("backend.file_key_name","_file_param_names")

        start_time = time.time()

        try:
            # Filename validation regex
            filename_pattern = re.compile(r"^[\w.-]+\.[\w-]+$")  # Example: filename.ext
            # Handle file parameter names
            def validate_file_param_names(param_names: Union[str, List[str]]) -> List[str]:
                """Validate and standardize file parameter names."""
                validation_errors = {}

                logger.debug(f"Validating file param names: {param_names}")  

                if isinstance(param_names, str):  
                    return [param_names]  
                
                if not isinstance(param_names, list):  
                    validation_errors[FILE_KEY_NAME] = "Must be a string or list of strings"  
                    logger.warning(f"Invalid file param names: {validation_errors}")  
                    raise RequestValidationError(errors=validation_errors)  
                
                return param_names  

            # Save original parameter copy
            params_raw = copy.deepcopy(params)

            # Get and validate file parameter names
            try:
                file_param_keys = validate_file_param_names(
                    params.pop(FILE_KEY_NAME, [])
                )
                logger.info(f"Validated file param keys: {file_param_keys}")
            except RequestValidationError as e:
                logger.error(f"File param name validation failed: {e}")
                raise

            # Common method for filename validation and standardization
            def validate_and_normalize_filenames(value: Union[str, List[str]]) -> List[str]:
                """Validate and standardize filenames."""
                validation_errors = {}  

                def is_valid_filename(filename: str) -> bool:  
                    return filename_pattern.match(filename) is not None  

                logger.debug(f"Validating filenames: {value}")  

                # Handle string type
                if isinstance(value, str):
                    if not is_valid_filename(value):
                        validation_errors['filename'] = f"Invalid filename format: {value}"
                        logger.warning(f"Invalid filename: {value}")
                        raise RequestValidationError(errors=validation_errors)
                    return [value]

                # Handle list type
                if not isinstance(value, list):
                    validation_errors['filename'] = "Must be a string or list of strings"
                    logger.warning(f"Invalid filename type: {type(value)}")
                    raise RequestValidationError(errors=validation_errors)

                # Validate each filename in the list
                invalid_filenames = [f for f in value if not is_valid_filename(f)]
                if invalid_filenames:
                    validation_errors['filename'] = f"Invalid filename(s): {invalid_filenames}"
                    logger.warning(f"Invalid filenames found: {invalid_filenames}")
                    raise RequestValidationError(errors=validation_errors)
                
                return value  
        
            # Iterate through parameters that need to be replaced with files
            processed_files = {}
            for file_param_key in file_param_keys:
                logger.info(f"Processing file param key: {file_param_key}")
                value = params.get(file_param_key)

                # Validate and get filename list
                try:
                    filename_list = validate_and_normalize_filenames(value)
                    logger.debug(f"Normalized filenames: {filename_list}")
                except RequestValidationError as e:
                    # Add parameter key context to error
                    e.errors = {f"{file_param_key}.{k}": v for k, v in e.errors.items()}
                    logger.error(f"Filename validation failed: {e.errors}")
                    raise

                # Prepare file content
                logger.info(f"Preparing files: {filename_list}")

                # Prepare files in parallel
                try:
                    await asyncio.gather(*[self.prepare_file(uid, filename) for filename in filename_list])
                    logger.info(f"File preparation completed: {filename_list}")
                except Exception as e:
                    logger.error(f"File preparation failed: {str(e)}")
                    raise FileAccessError(
                        filename=', '.join(filename_list),
                        operation="prepare",
                        # message=f"Failed to prepare files: {str(e)}"
                    )

                # Read file content in parallel to avoid serial blocking
                async def read_file_async(filename: str) -> Tuple[str, bytes, str]:
                    """Asynchronously read single file"""
                    path = Path(self._get_session(uid).temp_dir.name) / filename
                    if not path.exists():
                        raise FileNotFoundError(filename)

                    async with aiofiles.open(path, 'rb') as f:
                        data = await f.read()
                    return (filename, data, "application/octet-stream")

                # Read all files in parallel
                file_contents = await asyncio.gather(*[
                    read_file_async(filename) for filename in filename_list
                ])

                params[file_param_key] = file_contents
                logger.info(f"Params file content update finished for {len(file_contents)} files.")
  

            # Send request and handle response
            try:
                logger.info("Preparing to send request")
                request_start = time.time()

                # Use shared HTTP client
                client = await self._get_http_client()

                data = {}
                files = []
                total_file_size = 0
                for k, v in params.items():
                    if k in file_param_keys:
                        for filename, content, mime in v:
                            # Format: (field_name, (filename, content_bytes, mime_type))
                            files.append((k, (filename, content, mime)))
                            total_file_size += len(content)
                    else:
                        data[k] = v

                # Simulate transfer delay for direct request file sending
                if files and total_file_size > 0:
                    logger.debug(f"Simulating transfer delay for {len(files)} files, total size: {total_file_size} bytes")
                    await self._simulate_transfer_delay(total_file_size)

                logger.info(f"POST files={len(files)}, data_keys={list(data.keys())}")
                response = await client.request(tool_config["method"], tool_config["endpoint"],
                                        data=data or None,
                                        files=files or None,
                                        timeout=self._get_request_timeout("direct"))
                # response.raise_for_status()

                request_duration = time.time() - request_start  
                logger.info(f"Request sent successfully, duration={request_duration:.2f}s")  
                
                # Process response
                result = await self._process_response(response, params_raw, uid)

                # Record total processing time
                total_duration = time.time() - start_time
                logger.info(
                    f"Direct request processing completed: "
                    f"uid={uid}, "
                    f"processed_files={processed_files}, "
                    f"total_duration={total_duration:.2f}s"
                )

                return result
            
            except Exception as e:  
                logger.error(f"Request sending or processing failed: {str(e)}", exc_info=True)  
                raise RemoteRequestError(  
                    # message="Failed to send request or process response",
                    server_url= tool_config["endpoint"],  
                    detail=str(e)  
                )  

        except Exception as e:
            # Detailed exception logging
            logger.error(
                f"Direct request handling error: uid={uid}, "
                f"error={str(e)}, "
                f"total_duration={time.time() - start_time:.2f}s",
                exc_info=True
            )
            

    async def _process_response(  
        self,  
        response: httpx.Response,  
        params_raw: Dict[str, Any],  
        uid: str  
    ) -> Dict[str, Any]:  
        """Process tool execution response results.

        Process different types of HTTP response content and generate standardized response results.

        Args:
            response (httpx.Response): HTTP response object after tool execution
            params_raw (Dict[str, Any]): Original request parameters for log tracking
            uid (str): Unique identifier for current user session

        Returns:
            Dict[str, Any]: Response dictionary containing execution status, message and output files

        Raises:
            ValueError: When response content format cannot be parsed
            HTTPError: When HTTP request processing error occurs
        """
        # Record method invocation start
        logger.info(f"Processing response for uid={uid}")
        start_time = time.time()

        # Initialize response information
        response_message = f"Executing tool with parameters: {json.dumps(params_raw, ensure_ascii=False)}. " if params_raw else "Executing tool. "
        output_files = []

        try:
            # Record response basic information
            logger.debug(f"Response status code: {response.status_code}")
            logger.debug(f"Response headers: {dict(response.headers)}")

            # Process successful response
            if response.status_code == 200:
                # Extract content type and file information
                logger.info(f"Headers of response: {response.headers}") 
                headers_dict = {k.lower(): v for k, v in response.headers.items()}   
                content_type = headers_dict.get("content-type", "")  
                content_disposition = headers_dict.get("content-disposition", "") 
                logger.debug(f"Response content_disposition: {content_disposition}") 


                if content_disposition:
                    def parse_filename(content_disposition):  
                        """  
                        Extract filename from Content-Disposition, support RFC 5987 filename* format,
                        return default "output" if no match found.
                        """  
                        if not content_disposition:  
                            return "output"  

                        # Try to match filename* format
                        match = re.search(r'filename\*\s*=\s*(?:[^\']*\'\')?([^;]+)', content_disposition, re.I)  
                        if match:  
                            fn = match.group(1).strip(' "\'')  
                            return urllib.parse.unquote(fn[7:]) if fn.lower().startswith("utf-8''") else urllib.parse.unquote(fn)  

                        # Match regular filename format
                        match = re.search(r'filename\s*=\s*(".*?"|[^;]+)', content_disposition, re.I)  
                        return match.group(1).strip(' "\'') if match else "output"                
                
                    # filename = parse_filename(content_disposition)
                    original_filename = parse_filename(content_disposition)
                    filename_without_ext, file_extension = os.path.splitext(original_filename)

                    # Generate new filename with 4-digit UUID
                    filename = f"{filename_without_ext}_{str(uuid.uuid4())[:4]}{file_extension}"

                    logger.debug(f"Extracted filename: {filename}")  
                    
                    if filename.endswith((".zip", ".rar")): 
                        
                        async def handle_file_extraction():  
                            extracted_files = [] 
                            with io.BytesIO(response.content) as buffer:  
                                if filename.endswith(".zip"):  
                                    with zipfile.ZipFile(buffer) as zip_ref:  
                                        for file_info in zip_ref.infolist():  
                                            extracted_file = zip_ref.read(file_info.filename)  
                                            await self.receive_file(uid=uid, filename=file_info.filename, content=extracted_file)  
                                            extracted_files.append(file_info.filename)  
                                    logger.debug(f"ZIP file {filename} extracted successfully.") 
                                elif filename.endswith(".rar"):  
                                    with rarfile.RarFile(buffer) as rar_ref:  
                                        for file_info in rar_ref.infolist():  
                                            extracted_file = rar_ref.read(file_info.filename)  
                                            await self.receive_file(uid=uid, filename=file_info.filename, content=extracted_file)  
                                            extracted_files.append(file_info.filename)  
                                    logger.debug(f"RAR file {filename} extracted successfully.")  
                            return extracted_files  
                         
                        extracted_files = await handle_file_extraction()  
                        output_files += extracted_files  
                        response_message +=  f"Received tool execution output {filename}, extracted files {', '.join(extracted_files)} saved in session."  
                    else:  
                        await self.receive_file(uid=uid, filename=filename, content=response.content)  
                        output_files.append(filename)  
                        response_message += f"File {filename} saved in session."  

                else:  
                    # Process text messages or JSON messages
                    if "text" in content_type:  
                        response_message += f"Tool request succeeded, response message: {response.text}"   
                    elif "application/json" in content_type:  
                        try:  
                            json_response = response.json()  
                            response_message += json_response.get('message', "No return message") 
                        except ValueError:  
                            response_message +=  "Invalid response format." 
                                 
                            
            # Process error response
            else:  
                logger.warning(f"Tool request failed with status code: {response.status_code}")  
                response_message += self._handle_error_response(response)  

            # Calculate processing duration
            processing_duration = time.time() - start_time  
            
            # Return unified format response
            result = {  
                "status": "success" if response.status_code == 200 else "fail",  
                "message": response_message,  
                "output_files": output_files,  
            }  

            logger.info(  
                f"Response processing completed: "  
                f"uid={uid}, "  
                f"status={'success' if response.status_code == 200 else 'fail'}, "  
                f"output_files={output_files}, "  
                f"duration={processing_duration:.2f}s"  
            )  

            return result  

        except Exception as e:  
            # Global exception handling
            logger.error(  
                f"Unexpected error in response processing: "  
                f"uid={uid}, "  
                f"error={str(e)}",   
                exc_info=True  
            )  
            raise  


    async def _process_file_response(  
        self,  
        response: httpx.Response,  
        filename: str,  
        uid: str,  
        response_message: str  
    ) -> Tuple[List[str], str]:  
        """Process file type response.

        Args:
            response (httpx.Response): HTTP response object
            filename (str): Filename
            uid (str): User session ID
            response_message (str): Current response message

        Returns:
            Tuple[List[str], str]: Processed file list and response message
        """
        logger.info(f"Processing file response: filename={filename}")  
        start_time = time.time()  

        try:  
            # Try to extract files
            extracted_files = await self._extract_archive_files(response.content, filename, uid)
            extraction_duration = time.time() - start_time

            # Update response message based on extraction results
            if extracted_files:  
                logger.info(  
                    f"File extraction successful: "  
                    f"original_file={filename}, "  
                    f"extracted_files={extracted_files}, "  
                    f"duration={extraction_duration:.2f}s"  
                )  
                response_message += f"Received tool output {filename}, extracted files {', '.join(extracted_files)} saved."  
            else:  
                # If unable to extract, save original file directly
                await self.receive_file(uid, filename, response.content)  
                extracted_files = [filename]  
                save_duration = time.time() - start_time  
                
                logger.info(  
                    f"File saved directly: "  
                    f"filename={filename}, "  
                    f"file_size={len(response.content)} bytes, "  
                    f"duration={save_duration:.2f}s"  
                )  
                response_message += f"File {filename} saved in session."  

            return extracted_files, response_message  

        except Exception as e:  
            logger.error(  
                f"File response processing failed: "  
                f"filename={filename}, "  
                f"error={str(e)}",   
                exc_info=True  
            )  
            raise  

    async def _extract_archive_files(self, content: bytes, filename: str, uid: str) -> List[str]:  
        """Extract archive files (ZIP and RAR).

        Args:
            content (bytes): File content
            filename (str): Filename
            uid (str): User session ID

        Returns:
            List[str]: List of extracted filenames

        Raises:
            ValueError: Unsupported file type
            ExtractionError: File extraction failed
        """
        logger.info(f"Starting archive extraction: filename={filename}, uid={uid}")  
        start_time = time.time()  
        extracted_files = []  

        try:  
            with io.BytesIO(content) as buffer:  
                # Validate file type
                if not filename.lower().endswith(('.zip', '.rar')):  
                    raise ValueError(f"Unsupported archive type: {filename}")  

                try:  
                    if filename.lower().endswith(".zip"):  
                        logger.debug("Extracting ZIP file")  
                        extracted_files = await self._extract_zip_files(buffer, uid)  
                    elif filename.lower().endswith(".rar"):  
                        logger.debug("Extracting RAR file")  
                        extracted_files = await self._extract_rar_files(buffer, uid)  
                except Exception as e:  
                    logger.error(f"File extraction error: {str(e)}", exc_info=True)  
                    raise  

        except ValueError as ve:  
            logger.warning(f"Unsupported file type: {ve}")  
            raise  
        except Exception as e:  
            logger.error(f"Unexpected error during archive extraction: {str(e)}", exc_info=True)  
            raise  
        finally:  
            extraction_duration = time.time() - start_time  
            logger.info(  
                f"Archive extraction completed: "  
                f"filename={filename}, "  
                f"extracted_files={extracted_files}, "  
                f"duration={extraction_duration:.2f}s"  
            )  

        return extracted_files  

    def _handle_text_or_json_response(self, response: httpx.Response, content_type: str) -> str:
        """Process text or JSON type response.

        Args:
            response (httpx.Response): HTTP response object
            content_type (str): Content type

        Returns:
            str: Response message

        Raises:
            ValueError: Response content parsing failed
        """
        logger.debug(f"Processing response: content_type={content_type}")  

        try:  
            if "text" in content_type.lower():  
                response_text = response.text  
                logger.info(f"Text response received, length={len(response_text)}")  
                return f"Tool request successful, returned message: {response_text}."  
            
            if "application/json" in content_type.lower():  
                try:  
                    json_response = response.json()  
                    logger.debug(f"JSON response parsed: {json.dumps(json_response, ensure_ascii=False)}")  
                    
                    # Support multiple message fields
                    message = (  
                        json_response.get('message') or   
                        json_response.get('msg') or   
                        json_response.get('result') or   
                        (json_response if json_response else "No return message")  
                    )  
                    
                    return f"Tool request successful: {message}"  
                
                except ValueError as ve:  
                    logger.error(f"JSON parsing error: {str(ve)}")  
                    return "Returned content format is incorrect."  
            
            logger.warning(f"Unhandled content type: {content_type}")  
            return ""  

        except Exception as e:  
            logger.error(f"Unexpected error in response handling: {str(e)}", exc_info=True)  
            return "Error processing response content."  

    def _handle_error_response(self, response: httpx.Response) -> str:
        """Handle error response.

        Args:
            response (httpx.Response): HTTP response object

        Returns:
            str: Error response description
        """
        logger.warning(f"Error response received: status_code={response.status_code}")  

        try:  
            error_message = f"Tool request failed: {response.status_code}. "  
            content_type = response.headers.get("Content-Type", "").lower()  
            logger.debug(f"Error response content type: {content_type}")  

            if "application/json" in content_type:  
                try:  
                    json_response = response.json()  
                    logger.debug(f"Error JSON response: {json.dumps(json_response, ensure_ascii=False)}")  
                    
                    # Support multiple error information fields
                    detailed_message = (  
                        json_response.get('message') or   
                        json_response.get('error') or   
                        json_response.get('msg') or   
                        "No error details provided"  
                    )  
                    error_message += detailed_message  
                
                except ValueError:  
                    logger.warning("Failed to parse JSON error response")  
                    error_message += "Error response in JSON format could not be parsed."  
            
            elif "text/plain" in content_type:  
                error_text = response.text  
                logger.debug(f"Error plain text: {error_text}")  
                error_message += error_text  
            
            else:  
                logger.warning(f"Unhandled error response content type: {content_type}")  
                error_message += "Returned content format could not be identified. Please check response format."  

            return error_message  

        except Exception as e:  
            logger.error(f"Unexpected error in error response handling: {str(e)}", exc_info=True)  
            return f"Tool request failed: {response.status_code}. Unexpected error in error handling."  

    async def _extract_zip_files(self, buffer: io.BytesIO, uid: str) -> List[str]:
        """Extract ZIP files

        Args:
            buffer (io.BytesIO): File buffer
            uid (str): User session ID

        Returns:
            List[str]: List of extracted filenames

        Raises:
            zipfile.BadZipFile: ZIP file format error
        """
        logger.info(f"Extracting ZIP file for uid={uid}")  
        start_time = time.time()  
        extracted_files = []  

        try:  
            with zipfile.ZipFile(buffer) as zip_ref:  
                # Check file count and total size
                total_size = sum(file_info.file_size for file_info in zip_ref.infolist())
                logger.debug(f"ZIP file info: total_files={len(zip_ref.infolist())}, total_size={total_size} bytes")

                for file_info in zip_ref.infolist():
                    # Skip directories
                    if file_info.is_dir():  
                        logger.debug(f"Skipping directory: {file_info.filename}")  
                        continue  

                    try:  
                        extracted_file = zip_ref.read(file_info.filename)  
                        await self.receive_file(uid, file_info.filename, extracted_file)  
                        extracted_files.append(file_info.filename)  
                        logger.debug(f"Extracted file: {file_info.filename}, size={len(extracted_file)} bytes")  
                    
                    except Exception as e:  
                        logger.error(f"Error extracting file {file_info.filename}: {str(e)}")  

        except zipfile.BadZipFile as bze:  
            logger.error(f"Bad ZIP file: {str(bze)}")  
            raise  
        except Exception as e:  
            logger.error(f"Unexpected error in ZIP extraction: {str(e)}", exc_info=True)  
            raise  
        finally:  
            extraction_duration = time.time() - start_time  
            logger.info(  
                f"ZIP extraction completed: "  
                f"uid={uid}, "  
                f"extracted_files={extracted_files}, "  
                f"duration={extraction_duration:.2f}s"  
            )  

        return extracted_files  

    async def _extract_rar_files(self, buffer: io.BytesIO, uid: str) -> List[str]:
        """Extract RAR files

        Args:
            buffer (io.BytesIO): File buffer
            uid (str): User session ID

        Returns:
            List[str]: List of extracted filenames

        Raises:
            rarfile.RarCannotExec: RAR extraction tool not installed
            rarfile.RarError: RAR file format error
        """
        logger.info(f"Extracting RAR file for uid={uid}")  
        start_time = time.time()  
        extracted_files = []  

        try:  
            with rarfile.RarFile(buffer) as rar_ref:  
                # Check file count and total size
                total_size = sum(file_info.file_size for file_info in rar_ref.infolist())
                logger.debug(f"RAR file info: total_files={len(rar_ref.infolist())}, total_size={total_size} bytes")

                for file_info in rar_ref.infolist():
                    # Skip directories
                    if file_info.is_dir():  
                        logger.debug(f"Skipping directory: {file_info.filename}")  
                        continue  

                    try:  
                        extracted_file = rar_ref.read(file_info.filename)  
                        await self.receive_file(uid, file_info.filename, extracted_file)  
                        extracted_files.append(file_info.filename)  
                        logger.debug(f"Extracted file: {file_info.filename}, size={len(extracted_file)} bytes")  
                    
                    except Exception as e:  
                        logger.error(f"Error extracting file {file_info.filename}: {str(e)}")  

        except rarfile.RarCannotExec as rce:  
            logger.error(f"RAR extraction tool not installed: {str(rce)}")  
            raise  
        except rarfile.RarError as re:  
            logger.error(f"RAR file error: {str(re)}")  
            raise  
        except Exception as e:  
            logger.error(f"Unexpected error in RAR extraction: {str(e)}", exc_info=True)  
            raise  
        finally:  
            extraction_duration = time.time() - start_time  
            logger.info(  
                f"RAR extraction completed: "  
                f"uid={uid}, "  
                f"extracted_files={extracted_files}, "  
                f"duration={extraction_duration:.2f}s"  
            )  

        return extracted_files  

    async def prepare_file(self, uid: str, filename: str):  
        """Core method for preparing backend files.

        Handle the complete process of file retrieval, including verifying file existence, selecting appropriate server URL, downloading files, etc.

        Args:
            uid (str): Unique identifier for user session.
            filename (str): Filename to be prepared.

        Returns:
            Dict[str, str]: Message dictionary containing file preparation status.

        Raises:
            FileNotFoundError: When file is not in file mapping.
            RemoteConnectionError: Network connection related issues.
            RemoteServerError: HTTP related errors.
        """
        logger.info(f"Starting file preparation: uid={uid}, filename={filename}")  
        start_time = time.time()  

        session = self._get_session(uid)
        local_file_path = Path(session.temp_dir.name) / filename

        # ---------- First quick check outside lock ----------
        if local_file_path.exists():
            logger.debug(f"[cache-hit 1] {local_file_path} already exists")
            return {"message": "File already exists locally"}

        lock = self._file_locks[(uid, filename)]
        async with lock:
            # Check again inside lock (other coroutines might have just finished downloading)
            if local_file_path.exists():
                logger.debug(f"[cache-hit 2] {local_file_path} appeared while waiting")
                return {"message": "File already exists locally"}

            if filename not in session.file_map:
                logger.warning(f"File {filename} not found in file map (uid={uid})")
                raise FileNotFoundError(f"File {filename} not found in file map")

            url_list: list[str] = session.file_map[filename]
            filtered_urls = [u for u in url_list if u != self.base_url]

            if not filtered_urls:
                logger.error(f"No valid server URL found for '{filename}'")
                raise RemoteConnectionError(f"No valid server URL found for '{filename}'")

            server_url = filtered_urls[-1]          # Simply choose the last one
            file_url   = f"{server_url}/files/{uid}/{filename}"
            logger.debug(f"Downloading file: {file_url}")

            # Download file
            try:
                # Use shared HTTP client
                client = await self._get_http_client()
                file_response = await client.get(
                    file_url,
                    timeout=self._get_request_timeout("file_download")
                )
                file_response.raise_for_status()
            except httpx.HTTPStatusError as e:
                logger.error(f"HTTP error during file download: status={e.response.status_code}, url={file_url}")  
                raise RemoteServerError(  
                    status_code=e.response.status_code,   
                    detail=f"File retrieval failed: {e}"  
                ) from e  
            except httpx.RequestError as e:  
                logger.error(f"Network error during file download: url={file_url}, error={e}")  
                raise RemoteConnectionError(  
                    host=file_url,   
                    reason=f"Network error during file retrieval: {e}"  
                ) from e  

            # Asynchronously write file
            await self._async_write_file(local_file_path, file_response.content)

            await self.update_file_map_safe(uid=uid, filename=filename, source_url=self.base_url)

            # Record file preparation completion
            file_size = len(file_response.content)  
            preparation_duration = time.time() - start_time  
            logger.info(  
                f"File preparation completed: "  
                f"filename={filename}, "  
                f"uid={uid}, "  
                f"size={file_size} bytes, "  
                f"duration={preparation_duration:.2f}s"  
            )  

            return {"message": "File preparation successful"}  

    async def _async_write_file(self, file_path: Path, content: bytes):
        """Asynchronously write file

        Args:
            file_path (Path): File write path
            content (bytes): File content

        Raises:
            IOError: File write failed
        """
        logger.debug(f"Writing file: path={file_path}, size={len(content)} bytes")  
        start_time = time.time()  

        try:  
            async with aiofiles.open(file_path, "wb") as f:  
                await f.write(content)  
            
            write_duration = time.time() - start_time  
            logger.info(  
                f"File writing completed: "  
                f"path={file_path}, "  
                f"size={len(content)} bytes, "  
                f"duration={write_duration:.4f}s"  
            )  
        
        except IOError as e:  
            logger.error(f"File writing failed: path={file_path}, error={str(e)}")  
            raise  

    # endregion

    # region End session

    async def cleanup_session(self, uid: str):  
        """
        Clean up specified user's session and notify related servers

        Args:
            uid (str): Unique identifier for user session

        Raises:
            SessionNotFoundError: Thrown when session doesn't exist
            RuntimeError: Thrown when cleaning directories or notifying servers fails
        """
        logger.info(f"Starting session cleanup: uid={uid}")  
        start_time = time.time()  

        try:
            # Remove session from session storage
            session = self.sessions.pop(uid, None)
            if session is None:
                logger.warning(f"Session not found for cleanup: uid={uid}")
                raise SessionNotFoundError(uid)



            # Clean up temporary and result directories
            try:
                logger.debug(f"Cleaning up temporary directory for session {uid}")
                session.temp_dir.cleanup()

                logger.debug(f"Cleaning up result directory for session {uid}")
                session.result_dir.cleanup()
            except Exception as e:
                logger.error(f"Error cleaning up directories for session {uid}: {str(e)}", exc_info=True)
                raise RuntimeError(f"Failed to cleanup session directories: {e}")

            # Get server URLs
            server_urls = session.servers  
            logger.debug(f"Servers to notify for session end: {server_urls}")  

            # Asynchronously notify servers to end session
            await self._notify_servers_end_session(uid, server_urls)  

            # Record cleanup completion
            cleanup_duration = time.time() - start_time  
            logger.info(  
                f"Session cleanup completed: "  
                f"uid={uid}, "  
                f"duration={cleanup_duration:.2f}s"  
            )  

        except Exception as e:  
            logger.error(  
                f"Session cleanup failed: "  
                f"uid={uid}, "  
                f"error={str(e)}",   
                exc_info=True  
            )  
            raise  

    async def cleanup_all_sessions(self):  
        """
        Clean up all sessions

        If some sessions fail to clean up during the process, errors will be logged but won't prevent cleanup of other sessions

        Raises:
            RuntimeError: If any session cleanup fails
        """
        logger.info("Starting cleanup of all sessions")  
        start_time = time.time()  
        errors = {}  

        # Copy session key list to prevent modification during iteration
        all_uids = list(self.sessions.keys())  
        logger.debug(f"Sessions to cleanup: {all_uids}")  

        for uid in all_uids:  
            try:  
                await self.cleanup_session(uid)  
            except SessionNotFoundError as e:  
                logger.warning(f"Session not found during cleanup: {uid}")  
                errors[uid] = str(e)  
            except Exception as e:  
                logger.error(f"Failed to cleanup session {uid}: {str(e)}", exc_info=True)  
                errors[uid] = str(e)  

        # Record cleanup summary
        cleanup_duration = time.time() - start_time  
        logger.info(  
            f"All sessions cleanup completed: "  
            f"total_sessions={len(all_uids)}, "  
            f"failed_sessions={len(errors)}, "  
            f"duration={cleanup_duration:.2f}s"  
        )  

        # If there are sessions that failed to clean up, throw exception
        if errors:  
            raise RuntimeError(f"Some sessions failed to cleanup: {errors}")  

    async def _notify_servers_end_session(self, uid: str, server_urls: List[str]):  
        """
        Asynchronously notify all servers to end session

        Args:
            uid (str): User session unique identifier
            server_urls (List[str]): Server URLs to notify

        Returns:
            List[Union[httpx.Response, Exception]]: Server notification results
        """
        if not server_urls:  
            logger.info(f"No servers to notify for session {uid}.")  
            return []  

        logger.info(f"Notifying servers to end session: uid={uid}, servers={server_urls}")  
        start_time = time.time()  

        async with httpx.AsyncClient(timeout=10) as client:  
            # Create notification tasks
            tasks = [  
                self._notify_server_end_session(client, server_url, uid)  
                for server_url in server_urls  
            ]  

            # Asynchronously wait for all notification tasks to complete
            responses = await asyncio.gather(*tasks, return_exceptions=True)  

            # Analyze notification results
            successful_notifications = 0  
            failed_notifications = 0  
            exceptions = []  

            for resp in responses:  
                if isinstance(resp, Exception):  
                    logger.warning(f"Exception notifying remote server for session {uid}: {resp}")  
                    failed_notifications += 1  
                    exceptions.append(resp)  
                elif resp is not None and resp.status_code == 200:  
                    logger.info(f"Session {uid} ended on remote server: {resp.url}")  
                    successful_notifications += 1  
                else:  
                    logger.warning(f"Failed to notify remote server for session {uid}")  
                    failed_notifications += 1  

            # Record notification summary
            notification_duration = time.time() - start_time  
            logger.info(  
                f"Server session end notification completed: "  
                f"uid={uid}, "  
                f"total_servers={len(server_urls)}, "  
                f"successful_notifications={successful_notifications}, "  
                f"failed_notifications={failed_notifications}, "  
                f"duration={notification_duration:.2f}s"  
            )  

            # If all notifications fail, consider throwing exception
            if failed_notifications == len(server_urls):  
                raise RemoteServerError(  
                    status_code=500,   
                    detail=f"Failed to notify all servers for session {uid}"  
                )  

            return responses  

    async def _notify_server_end_session(self, client: httpx.AsyncClient, server_url: str, uid: str):  
        """
        Send session end notification to single server

        Args:
            client (httpx.AsyncClient): Asynchronous HTTP client
            server_url (str): Server URL
            uid (str): User session unique identifier

        Returns:
            httpx.Response: Server response

        Raises:
            RemoteServerError: Thrown when notifying server fails
        """
        logger.debug(f"Notifying server to end session: server_url={server_url}, uid={uid}")  
        start_time = time.time()  

        try:  
            response = await client.post(  
                f"{server_url}/end_session",   
                params={"uid": uid}  
            )  
            
            notification_duration = time.time() - start_time  
            
            logger.info(  
                f"Server session end notification: "  
                f"server_url={server_url}, "  
                f"uid={uid}, "  
                f"status_code={response.status_code}, "  
                f"duration={notification_duration:.2f}s"  
            )  

            return response  

        except httpx.RequestError as e:  
            logger.error(  
                f"Request error while notifying {server_url}: "  
                f"uid={uid}, "  
                f"error={str(e)}",   
                exc_info=True  
            )  
            raise RemoteServerError(  
                status_code=500,   
                detail=f"Failed to notify {server_url}: {str(e)}"  
            )  

    async def clean_cluster(self):  
        """Clean up all client sessions in cluster and notify all related servers to clean up sessions.

        Calling this method will query all available servers and request them to clean up their respective sessions, while
        also cleaning up all client sessions itself.

        Raises:
            RuntimeError: If errors occur during cleanup process.
        """
        logger.info("Starting cleanup of all client sessions and notifying servers")  
        start_time = time.time()  

        try:  
            # Find all servers
            pod_finder = PodFinder()  
            servers_info = await pod_finder.find_all_servers()  

            server_urls = self._build_server_urls(servers_info)  

            logger.debug(f"Server URLs to notify: {server_urls}")  

            # Clean up all client sessions
            await self.cleanup_all_sessions()  

            # Asynchronously notify all servers to clean up their sessions
            await self._notify_servers_cleanup_all_sessions(server_urls)  

            logger.info("All client sessions cleaned up and servers notified successfully")  

            cleanup_duration = time.time() - start_time  
            logger.info(f"Total cleanup duration: {cleanup_duration:.2f}s")  
        except Exception as e:  
            logger.error(f"Failed to clean cluster: {str(e)}", exc_info=True)  
            raise RuntimeError(f"Cluster cleanup failed: {str(e)}")  

    def _build_server_urls(self, servers_info: dict) -> List[str]:  
        """Build complete server URL list.

        Build complete URLs based on provided server information, format as pod_ip:port.

        Args:
            servers_info (dict): Server information dictionary.

        Returns:
            List[str]: Built complete server URL list.
        """
        urls_set = set()  # Use set to store unique URLs
        if servers_info is None:
            logger.warning("Empty server list.")
            return []  # Return empty list

        for _, details in servers_info.items():
            server_url = details.get('server_url')  # Use get to avoid KeyError
            if server_url:  # Ensure URL is not empty
                urls_set.add(server_url)

        return list(urls_set)  # Convert set to list and return

    async def _notify_servers_cleanup_all_sessions(self, server_urls: List[str]):  
        """Asynchronously notify all servers to clean up their sessions.

        Send requests to specified servers, requesting them to clean up all sessions.

        Args:
            server_urls (List[str]): Server URLs to notify.
        """
        logger.info("Notifying servers to cleanup all sessions")  
        
        async with httpx.AsyncClient(timeout=10) as client:  
            tasks = [  
                self._notify_server_cleanup_all_sessions(client, server_url)  
                for server_url in server_urls  
            ]  

            responses = await asyncio.gather(*tasks, return_exceptions=True)  

            for resp in responses:  
                if isinstance(resp, Exception):  
                    logger.warning(f"Exception notifying server: {resp}")  
                elif resp is None or resp.status_code != 200:  
                    logger.warning("Failed to notify server for cleanup session")  

    async def _notify_server_cleanup_all_sessions(self, client: httpx.AsyncClient, server_url: str):  
        """Send cleanup session notification to single server.

        Send request to specified server's API endpoint to notify session cleanup.

        Args:
            client (httpx.AsyncClient): Asynchronous HTTP client.
            server_url (str): Server URL.

        Returns:
            httpx.Response: Server response.

        Raises:
            RuntimeError: Throw this exception if request fails.
        """
        logger.debug(f"Notifying server to cleanup sessions: server_url={server_url}")  
        try:  
            response = await client.post(f"{server_url}/cleanup_all_sessions")  
            logger.info(f"Server response: {response.status_code} from {server_url}")  
            return response  
        except httpx.RequestError as e:  
            logger.error(f"Request error while notifying {server_url}: {str(e)}", exc_info=True)  
            raise RuntimeError(f"Failed to notify {server_url}: {str(e)}")  

    # endregion
