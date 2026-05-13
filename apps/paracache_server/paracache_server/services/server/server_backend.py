import asyncio
import copy
import io
import json
import logging
import os
import re
import sys
import tempfile
import time
import urllib
import uuid
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiofiles
import httpx
import rarfile
from collections import defaultdict
from paracache_server.core.config import get_config
from paracache_server.core.errors import (FileAccessError, FileNotFoundError,
                                          RemoteServerError,
                                          RequestProcessingError,
                                          SessionAlreadyExistsError,
                                          SessionCreationError,
                                          SessionNotFoundError)
from paracache_server.core.logging import get_logger

from .server_session import ServerSession

logger = get_logger(__name__)


class ServerBackend:

    def __init__(self, base_url: str):
        """
        Server backend class
        1. Initialize an instance of ServerBackend class
        2. Assign passed base_url to instance attribute
        3. Initialize an empty dictionary sessions for storing sessions
        """
        self.base_url = base_url
        self.sessions: dict[str, ServerSession] = {}
        # One lock per uid; use defaultdict to avoid checking
        self._session_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._file_locks: dict[tuple[str, str], asyncio.Lock] = defaultdict(asyncio.Lock)



        # Shared HTTP client to improve connection reuse efficiency
        self._http_client: Optional[httpx.AsyncClient] = None
        self._client_lock = asyncio.Lock()

    async def _get_http_client(self) -> httpx.AsyncClient:
        """Get shared HTTP client instance"""
        if self._http_client is None or self._http_client.is_closed:
            async with self._client_lock:
                if self._http_client is None or self._http_client.is_closed:
                    # Configure connection pool to improve concurrent performance
                    limits = httpx.Limits(max_keepalive_connections=20, max_connections=100)
                    # Set default base timeout
                    default_timeout = httpx.Timeout(
                        connect=30.0,    # Connection timeout
                        read=60.0,       # Read timeout (default shorter)
                        write=30.0,      # Write timeout
                        pool=10.0        # Connection pool acquisition timeout
                    )
                    self._http_client = httpx.AsyncClient(limits=limits, timeout=default_timeout)
        return self._http_client

    def _get_request_timeout(self, request_type: str = "default") -> httpx.Timeout:
        """Get appropriate timeout configuration based on request type, uniformly use backend.server.timeout"""
        # Uniformly use backend.server.timeout configuration
        base_timeout = get_config("backend.server.timeout", 300)

        if request_type == "tool_request":
            # Tool request timeout configuration
            return httpx.Timeout(
                connect=30.0,
                read=base_timeout,
                write=60.0,  # File upload may need longer write time
                pool=10.0
            )
        elif request_type == "file_download":
            # File download timeout configuration
            return httpx.Timeout(
                connect=30.0,
                read=max(base_timeout, 120),  # At least 120 seconds, or use configured longer time
                write=30.0,
                pool=10.0
            )
        elif request_type == "callback":
            # Callback request timeout configuration
            return httpx.Timeout(
                connect=30.0,
                read=min(base_timeout, 60),  # Callback requests are usually faster
                write=30.0,
                pool=10.0
            )
        else:
            # Default timeout configuration
            return httpx.Timeout(
                connect=30.0,
                read=min(base_timeout, 60),
                write=30.0,
                pool=10.0
            )

    async def close(self):
        """Clean up resources"""
        if self._http_client and not self._http_client.is_closed:
            await self._http_client.aclose()

    def has_session(self, uid: str) -> bool:
        """
        Check if session with specified uid exists
        1. Check if uid exists in sessions dictionary
        2. Return boolean value indicating existence
        """
        return uid in self.sessions

    def _get_session(self, uid: str) -> ServerSession:
        """
        Get session with specified uid
        1. Try to get session with specified uid from sessions dictionary
        2. If session exists, return that session
        3. If session doesn't exist, throw SessionNotFoundError exception
        """
        if session := self.sessions.get(uid):
            return session
        raise SessionNotFoundError(uid)

    def _list_temp_files(self, dir_path: str) -> Any:
        """
        Get file list in specified directory, return error information if error occurs
        1. Try to read file list in specified directory
        2. If exception occurs during reading, return string containing error information
        """
        try:
            return os.listdir(dir_path)
        except Exception as e:
            raise RuntimeError(f"Error reading {dir_path}: {str(e)}")

    def get_session_info(self, uid: str) -> Dict[str, Any]:
        """
        Get server session information for specified uid,
        including uid, callback URL, temp directory path and file list in temp directory
        1. Get session with specified uid
        2. Get file list in session temp directory
        3. Return dictionary containing session information including uid, callback URL, temp directory path, file list and base_url
        """
        session = self._get_session(uid)
        temp_files = self._list_temp_files(session.temp_dir.name)
        return {
            "uid": session.uid,
            "callback_url": session.callback_url,
            "temp_dir": session.temp_dir.name,
            "temp_files": temp_files,
            "base_url": self.base_url,
        }

    def get_all_sessions_info(self) -> List[Dict[str, Any]]:
        """
        Get information for all server sessions,
        each session contains uid, callback URL, temp directory path and file list in corresponding temp directory
        1. Use list comprehension to simplify code
        2. Return list containing all session information
        """
        return [
            {
                "base_url": self.base_url,
                "uid": session.uid,
                "callback_url": session.callback_url,
                "temp_dir": session.temp_dir.name,
                "temp_files": self._list_temp_files(session.temp_dir.name),
            }
            for session in self.sessions.values()
        ]

    async def get_or_create_session(self, uid: str, user_url: str) -> ServerSession:
        # (1) Fast path: session already exists, return directly
        if uid in self.sessions:
            return self.sessions[uid]

        # (2) Get exclusive lock for this uid
        lock = self._session_locks[uid]
        async with lock:
            # (3) Check again after getting lock to prevent double creation
            if uid in self.sessions:
                return self.sessions[uid]

            # (4) Actually register and create session
            await self.register_user(uid, user_url)
            return self.sessions[uid]


    async def register_user(self, uid: str, user_url: str):
        """
        Backend function: register_user
        1. Create user file space based on input uid, initialize session
        2. If user already has existing session, throw SessionAlreadyExistsError
        3. Use async HTTP client to send registration request to user URL
        4. If response fails, throw RemoteServerError
        5. Add new session to sessions dictionary
        """
        if uid in self.sessions:
            raise SessionAlreadyExistsError(uid)

        # Use shared HTTP client
        client = await self._get_http_client()
        try:
            response = await client.post(
                f"{user_url}/register_server",
                params={"uid": uid, "server_url": self.base_url},
                timeout=self._get_request_timeout("callback")
            )
            response.raise_for_status()  # If response fails, throw exception
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            # Handle HTTP errors and request errors
            logger.error(f"Error while registering server: {str(e)}")
            status_code = e.response.status_code if isinstance(e, httpx.HTTPStatusError) else 502
            detail = f"Failed to register server: {e.response.text}" if hasattr(e, 'response') else f"Failed to register server due to network error: {str(e)}"
            raise RemoteServerError(status_code=status_code, detail=detail) from e
        except Exception as e:
            # Handle other unforeseen errors
            logger.error(f"Unexpected error while registering server: {str(e)}")
            raise RemoteServerError(status_code=500, detail=f"Unexpected error while registering server: {str(e)}") from e

        try:
            # Create session
            self.sessions[uid] = ServerSession(uid,callback_url=user_url)

        except Exception as e:
            # If exception occurs during session creation, ensure resources are cleaned up
            if uid in self.sessions:
                del self.sessions[uid]
            raise SessionCreationError(uid, str(e))  # Use custom exception

    async def receive_file(self, uid: str, filename: str, content: bytes):
        """
        Backend function: receive_file
        1. Get session based on uid (throw SessionNotFoundError if doesn't exist)
        2. Use file lock to ensure atomic write, avoid race conditions
        3. Write content to specified file in session temp directory; throw RuntimeError if write fails
        4. Update file mapping only after verifying file integrity
        5. Log debug information including receiving file and saving file operations
        """
        logger.info(f"Receive file {filename} (size: {len(content)} bytes)")
        session = self._get_session(uid)  # Will throw SessionNotFoundError if doesn't exist

        # Use file lock to ensure atomic write
        lock_key = (uid, filename)
        file_lock = self._file_locks[lock_key]

        async with file_lock:
            try:
                filepath = Path(session.temp_dir.name) / filename
                logger.info(f"Writing file {filename} for user {uid}")

                # Use async file I/O to write content, avoid blocking event loop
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

                # Brief delay to ensure filesystem is fully synchronized
                await asyncio.sleep(0.01)

                # Now safely update file mapping
                await self.update_file_map_safe(uid, filename)

            except Exception as e:
                logger.error(f"Failed to write file {filename} for user {uid}: {e}")

                # Clean up possibly existing incomplete file
                filepath = Path(session.temp_dir.name) / filename
                if filepath.exists():
                    try:
                        filepath.unlink()
                        logger.info(f"Cleaned up incomplete file {filename}")
                    except Exception as cleanup_error:
                        logger.error(f"Failed to cleanup incomplete file: {cleanup_error}")

                raise RuntimeError(f"Failed to save file {filename} for user {uid}: {str(e)}")

    async def update_file_map_safe(self, uid: str, filename: str, max_retries: int = 3):
        """
        Safe file mapping update with retry mechanism
        """
        logger.info(f"Updating file map for {filename} (with retries)")

        for attempt in range(max_retries):
            try:
                await self.update_file_map(uid, filename)
                logger.info(f"File map updated successfully for {filename}")
                return

            except Exception as e:
                logger.warning(f"File map update attempt {attempt + 1}/{max_retries} failed: {e}")

                if attempt == max_retries - 1:
                    logger.error(f"File map update failed after {max_retries} attempts for {filename}")
                    # Don't throw exception because file has been successfully saved
                    # But log error for subsequent handling
                else:
                    # Exponential backoff
                    wait_time = 0.1 * (2 ** attempt)
                    await asyncio.sleep(wait_time)

    async def update_file_map(self, uid: str, filename: str):
        """
        Method for updating file mapping
        1. Log filename for updating file mapping to debug log
        2. Get user session information
        3. Check if callback URL is configured, throw error if not configured
        4. Construct URL and parameters for sending request
        5. Use async HTTP client to send POST request and handle errors
        6. Return successful update status and related information
        7. Handle network request errors and other exceptions, log error and throw exception
        """
        logger.info(f"Update file map for file {filename}")
        session = self._get_session(uid)
        if not session.callback_url:
            logger.warning(f"Session {uid} has no callback URL configured")
            raise ValueError(f"Callback URL not set for session {uid}")

        post_url = f"{session.callback_url}/update_file_map"
        params = {"uid": uid, "filename": filename, "source_url": self.base_url}

        try:
            # Use shared HTTP client
            client = await self._get_http_client()
            response = await client.post(
                post_url,
                params=params,
                timeout=self._get_request_timeout("callback")
            )
            response.raise_for_status()  # Throw HTTPError when error occurs
            return {
                "status": "success",
                "message": "File map updated successfully",
                "data": {"uid": uid, "filename": filename, "source_url": self.base_url},
            }
        except httpx.HTTPStatusError as e:
            logger.error(
                f"HTTP error while updating filemap: {e.response.status_code} - {e.response.text}"
            )
            raise RemoteServerError(
                status_code=e.response.status_code,
                detail=f"Failed to update filemap: {e.response.text}",
            ) from e
        except httpx.RequestError as e:
            logger.error(f"Network error while updating filemap: {str(e)}")
            raise RemoteServerError(
                status_code=502,
                detail=f"Failed to update filemap due to network error: {str(e)}",
            ) from e
        except Exception as e:
            logger.error(f"Unexpected error while updating filemap: {str(e)}")
            raise RemoteServerError(
                status_code=500,
                detail=f"Unexpected error while updating filemap: {str(e)}",
            ) from e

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
            return filepath

        except Exception as e:
            logger.error(f"Error accessing file {filename}: {e}")
            raise RuntimeError(f"Error accessing file {filename}: {e}")


    # region Prepare file
    async def prepare_file(self, uid: str, filename: str):
        """
        Backend function: prepare_file
        1. Check if file exists locally; return ready message if exists
        2. If file doesn't exist, get file source URL and download file
        3. Asynchronously write file locally and return file preparation success message
        4. If HTTP error occurs when getting source URL or downloading file, log error and throw ValueError
        5. If network error or other exception occurs, log error and throw RuntimeError
        """
        logger.info(f"Prepare_file: uid:{uid}, filename:{filename}")
        session = self._get_session(uid)
        local_file_path = Path(session.temp_dir.name) / filename

        if local_file_path.exists():
            logger.debug(f"[cache-hit 1] {local_file_path} already exists")
            return {"message": "File already exists locally"}

        lock_key = (uid, filename)
        lock = self._file_locks[lock_key]

        async with lock:
            # After getting lock, check again if file already exists
            if local_file_path.exists():
                logger.info(f"[cache-hit 2] {filename} already exists for session {uid}.")
                return {"message": "File already exists locally"}

            try:
                # Get file source URL
                client = await self._get_http_client()
                response = await client.get(
                    f"{session.callback_url}/server_url/{uid}/{filename}",
                    timeout=self._get_request_timeout("callback")
                )
                response.raise_for_status()
                server_url = response.json().get("server_url")
                logger.info(
                    f"Successfully get File {filename} source url: {server_url}."
                )

                if not server_url:
                    logger.error(f"Server URL not found for {filename} in session {uid}.")
                    raise ValueError(f"File source URL not found for {filename}")

                # Download file
                file_url = f"{server_url}/files/{uid}/{filename}"
                file_response = await client.get(
                    file_url,
                    timeout=self._get_request_timeout("file_download")
                )
                file_response.raise_for_status()

                # Asynchronously write file
                await self._async_write_file(local_file_path, file_response.content)
                logger.info(f"File {filename} downloaded successfully for session {uid}. Saved in {local_file_path}")
                await self.update_file_map(uid=uid, filename=filename)
                return {"message": "File prepared successfully"}

            except httpx.HTTPStatusError as e:
                logger.error(f"HTTP error while fetching {filename} for session {uid}: {e}")
                raise FileNotFoundError(
                    f"{filename}"
                ) from e
            except httpx.RequestError as e:
                logger.error(
                    f"Network error while fetching {filename} for session {uid}: {e}"
                )
                raise RuntimeError(
                    f"Network error while fetching {filename}: {str(e)}"
                ) from e
            except Exception as e:
                logger.error(
                    f"Unexpected error while preparing file {filename} for session {uid}: {e}"
                )
                raise RuntimeError(f"Internal Server Error: {str(e)}") from e

    async def _async_write_file(self, file_path: Path, content: bytes):
        """
        Backend helper function: _async_write_file
        1. Asynchronously open specified file path for writing binary data
        2. Write received content to file
        """
        async with aiofiles.open(file_path, "wb") as f:
            await f.write(content)

    # endregion

    # region tool_api
    async def tool_api(
        self, user_url: str, uid: str, tool_endpoint: str, method: str, params: dict
    ):
        """
        Tool API asynchronous invocation method
        1. Check if user session exists, register user if not exists
        2. Get user session
        3. Process file information in parameters, ensure filenames comply with specifications
        4. Use asynchronous approach to prepare files and wait for all tasks to complete, handle file not found exceptions
        5. Read existing file content and update corresponding keys in params dictionary with file content
        6. Send request to specified tool endpoint and handle exceptions that may occur during request
        7. Judge request result based on response status code, handle success cases and extract returned filenames
        8. Handle cases where returned content is ZIP or RAR files, decompress and save files
        9. Handle response content cases, directly save files or record request failure information
        10. Return processed response information
        """
        logger.info(
            f"in session tool api: user_url={user_url}, uid={uid}, tool_endpoint={tool_endpoint}, method={method}, params={params}"
        )

        # 1. Session creation and retrieval
        session = await self.get_or_create_session(uid, user_url)

        # 2. Replace file information in parameters
        filename_pattern = re.compile(r"^[\w.-]+\.[\w-]+$")
        start_time = time.time()

        file_key_name = get_config("backend.file_key_name", "_file_param_names")
        file_param_keys = params.get(file_key_name, [])
        if isinstance(file_param_keys, str):
            file_param_keys = [file_param_keys]  # Ensure it's a list
        elif not isinstance(file_param_keys, list):
            raise ValueError(f"`{file_key_name}` should be a string or a list.")  # More specific exception

        # Delete _file_param_names parameter
        if file_key_name in params:
            del params[file_key_name]

        params_raw = copy.deepcopy(params)


        # Iterate through keys that need to be replaced with files
        for file_param_key in file_param_keys:
            value = params.get(file_param_key)

            # Check if the value corresponding to this key is string or list, and handle it
            if isinstance(value, str):
                if filename_pattern.match(value):  # Check if string matches filename format
                    value = [value]  # Convert to list
                else:
                    raise ValueError(f"Filename {value} does not match the format.")  # More specific exception
            elif isinstance(value, list):
                if not all(filename_pattern.match(filename) for filename in value):
                    raise ValueError(f"Filename list {value} contains invalid filenames.")   # More specific exception

            if isinstance(value, list) and all(filename_pattern.match(filename) for filename in value):  
                logger.info(f"Preparing files: {value}.")   
                # await asyncio.gather(*[self.prepare_file(uid, filename) for filename in value])  


                logger.info(f"Start prepare files at Server {self.base_url}.")
                # Use parallel approach to prepare files
                prepare_tasks = [
                    self.prepare_file(uid, filename)  # Directly call async function
                    for filename in value
                ]
                logger.info(f"Tasks prepared: {prepare_tasks}")
                await asyncio.gather(*prepare_tasks)  # Wait for all tasks to complete

                # Parallel reading of file content, avoid serial blocking
                async def read_file_async(filename: str) -> tuple[str, bytes, str]:
                    """Asynchronously read single file"""
                    path = Path(self._get_session(uid).temp_dir.name) / filename
                    logger.info(f'Check path {path}')
                    if not path.exists():
                        raise FileNotFoundError(filename)

                    async with aiofiles.open(path, 'rb') as f:
                        data = await f.read()
                    return (filename, data, "application/octet-stream")

                # Parallel reading of all files
                file_contents = await asyncio.gather(*[
                    read_file_async(filename) for filename in value
                ])

                params[file_param_key] = file_contents
                logger.info(f"Params file content update finished for {len(file_contents)} files.")


        end_time = time.time()
        elapsed_time = end_time - start_time
        logger.info(f"Server Backend prepare files duration time:{elapsed_time:.3f}s")

        # 3. Send request to tool endpoint
        logger.info(f"value pass in send request:{tool_endpoint},{method}")
        start_time = time.time()
        # Use shared HTTP client
        client = await self._get_http_client()
        try:
            data = {}
            files = []
            for k, v in params.items():
                if k in file_param_keys:
                    for filename, content, mime in v:
                        # Format: (field_name, (filename, content_bytes, mime_type))
                        files.append((k, (filename, content, mime)))
                else:
                    data[k] = v

            logger.info(f"POST files={len(files)}, data_keys={list(data.keys())}")
            response = await client.request(
                method,
                tool_endpoint,
                data=data or None,
                files=files or None,
                timeout=self._get_request_timeout("tool_request")
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error during tool request: {e}")
            raise RequestProcessingError(detail=f"Tool request failed: {e}")
        except httpx.RequestError as e:
            logger.error(f"Network error during tool request: {e}")
            raise RequestProcessingError(detail=f"Network error during tool request: {e}")
        except Exception as e:
            logger.error(f"Unexpected error during tool request: {e}")
            raise RequestProcessingError(detail=f"Unexpected error: {e}")
        
        end_time = time.time()
        elapsed_time = end_time - start_time
        logger.info(f"Server Backend request api duration time:{elapsed_time:.3f}s")

        if response.status_code != 200:  
            logger.error(f"Tool invoke failed: {response.status_code}. Response content: {response.text}")  
            
            # Build detailed error information
            response_message = f"Tool invoke failed with status code {response.status_code}. "

            if "application/json" in response.headers.get("Content-Type", ""):
                try:
                    json_response = response.json()
                    # Add failure-related messages
                    response_message += json_response.get('message', "Tool request failed, no return message.")
                except ValueError:
                    response_message += "Failed to parse JSON response."

            elif "text/plain" in response.headers.get("Content-Type", ""):
                response_message += response.text
            else:
                response_message += "The response content format is unrecognized. Please check the response format."

            # Throw exception for request processing failure
            raise RequestProcessingError(detail = response_message)



        # 4. Parse tool output
        """
        1. If status code is 200, further parse response
           Decide based on whether Content-Disposition exists:
           - File processing: decompress if compressed file, otherwise save directly.
           - Message processing: try to get information through text or json.
        2. Status code not 200 cases
           Error cases have been handled previously.
        3. Record execution status, execution information, file information.
        """
        response_message = (
            f"Executed tool with parameters: {params_raw}. " if params_raw else "Executed tool."
        )
        start_time = time.time()
        output_files = []  # Used to store output filenames

        # Status code check
        if response.status_code == 200:  
            logger.info(f"Headers of response: {response.headers}") 
            headers_dict = {k.lower(): v for k, v in response.headers.items()}   
            content_type = headers_dict.get("content-type", "")  
            content_disposition = headers_dict.get("content-disposition", "") 
            logger.info(f"Response content_disposition: {content_disposition}")  

            if content_disposition:
                # Extract filename from Content-Disposition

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
                logger.info(f'parsed filename:{filename}')
                
                                
                # Process file content
                async def handle_file_extraction():
                    extracted_files = []
                    with io.BytesIO(response.content) as buffer:
                        if filename.endswith(".zip"):
                            with zipfile.ZipFile(buffer) as zip_ref:
                                for file_info in zip_ref.infolist():
                                    extracted_file = zip_ref.read(file_info.filename)
                                    await self.receive_file(uid=uid, filename=file_info.filename, content=extracted_file)
                                    extracted_files.append(file_info.filename)
                            logger.info(f"ZIP file {filename} extracted successfully.")
                        elif filename.endswith(".rar"):
                            with rarfile.RarFile(buffer) as rar_ref:
                                for file_info in rar_ref.infolist():
                                    extracted_file = rar_ref.read(file_info.filename)
                                    await self.receive_file(uid=uid, filename=file_info.filename, content=extracted_file)
                                    extracted_files.append(file_info.filename)
                            logger.info(f"RAR file {filename} extracted successfully.")
                    return extracted_files
                
                if filename.endswith((".zip", ".rar")):  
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

        else:  
            pass

        end_time = time.time()  
        elapsed_time = end_time - start_time  
        logger.info(f"Server Backend process output contents duration time: {elapsed_time:.3f}s")  

        return {  
            "status": "success" if response.status_code == 200 else "fail",  
            "message": response_message,  
            "output_files": output_files,  
        }  

    # endregion

    async def cleanup_session(self, uid: str):
        """
        Backend function: cleanup_session
        1. Check if session exists, throw SessionNotFoundError if not exists for upper layer to catch and convert to HTTP error response
        2. Clean up file status tracking information
        3. Try to clean up temporary folders associated with session, and log possible errors
        4. Delete session record and return operation success status
        """
        if uid not in self.sessions:
            logger.warning(f"Attempted to end non-existent session {uid}")
            raise SessionNotFoundError(uid)


        # Try to clean up temporary folders associated with session
        try:
            self.sessions[uid].temp_dir.cleanup()
        except Exception as e:
            logger.error(f"Error cleaning up temp dir for session {uid}: {str(e)}")
            raise RuntimeError(
                f"Failed to clean up temp dir for session {uid}: {str(e)}"
            ) from e

        # Delete session record
        del self.sessions[uid]
        logger.info(f"Session {uid} successfully ended.")

    async def cleanup_all_sessions(self):  
        """
        cleanup_all_sessions
        1. Iterate through all sessions on server and try to clean up temporary folders for each session
        2. Delete all session records
        3. Return operation success status
        """
        if not self.sessions:
            logger.info("No active sessions to clean up.")
            return "No active sessions to clean up."

        # Collect failed sessions for subsequent reporting
        failed_cleanups = []

        # Iterate through all sessions
        for uid in list(self.sessions.keys()):  # Use list to avoid modifying dictionary during iteration
            try:
                # Try to clean up temporary folders associated with session
                self.sessions[uid].temp_dir.cleanup()
            except Exception as e:
                logger.error(f"Error cleaning up temp dir for session {uid}: {str(e)}")
                failed_cleanups.append(uid)  # Record failed sessions
                continue  # Continue trying to clean up other sessions

            # Delete session record
            del self.sessions[uid]  
            logger.info(f"Session {uid} successfully ended.")  

        if failed_cleanups:  
            return f"Cleaned up sessions, but failed for: {', '.join(failed_cleanups)}"  
        return "All sessions cleaned up successfully."  
