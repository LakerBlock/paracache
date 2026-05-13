import asyncio
import logging
import time
from pathlib import Path
from typing import Any, Dict, List

from fastapi import Body, FastAPI, File, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from paracache.core.errors import (RequestValidationError,
                                   SessionNotFoundError, catch_errors,
                                   setup_exception_handlers)
from paracache.core.logging import get_logger, log_execution_time

from .user_backend import UserBackend

logger = get_logger(__name__)  



def create_app(host: str, port: int, api_mode: str = "auto") -> FastAPI:
    app = FastAPI(
        title="Paracache User Service",
        description="User-facing API for Paracache platform",
    )

    app.state.host = host
    app.state.port = port
    app.state.backend = UserBackend(base_url=f"http://{host}:{port}", api_mode=api_mode)

    setup_exception_handlers(app, include_context=True)
    _register_routes(app)

    return app

def _register_routes(app: FastAPI):
    """
    Register all API routes

    Args:
        app (FastAPI): FastAPI application instance
    """

    @app.post("/create_session")
    @catch_errors(include_context=False)
    async def create_session():
        """
        Create new user session

        Returns:
            JSONResponse: Response containing session ID
        """
        session_id = await app.state.backend.create_session()
        return JSONResponse(content={
            "status": "success",
            "message": "Session created successfully",
            "uid": session_id,
        })

    @app.get("/user_session_info/{uid}")
    @catch_errors(include_context=False)
    async def get_user_session_info(uid: str):
        """
        Get session information for specified UID

        Args:
            uid (str): Session unique identifier

        Returns:
            Dict: Session detailed information
        """
        session_info = await app.state.backend.get_session_info(uid)
        return session_info

    @app.get("/get_cluster_info")
    @catch_errors(include_context=True)
    async def get_cluster_info_endpoint():
        """
        Get cluster information

        Returns:
            Dict: Cluster detailed information
        """
        cluster_info = await app.state.backend.get_cluster_info()
        logger.debug(f"Cluster info: {cluster_info}")
        return cluster_info

    @app.post("/register_server")
    @catch_errors(include_context=False)
    async def register_server(uid: str, server_url: str):
        """
        Register server

        Args:
            uid (str): Session unique identifier
            server_url (str): Server URL

        Returns:
            JSONResponse: Registration result
        """
        await app.state.backend.register_server(uid, server_url)
        return JSONResponse(content={
            "status": "success",
            "message": "Server registered successfully",
        })

    @app.post("/upload")
    @catch_errors(include_context=False)
    async def upload_file(uid: str, file: UploadFile = File(...)):
        """File upload interface.

        Receive and process user uploaded files.

        Args:
            uid (str): Unique identifier for user session
            file (UploadFile): File object to upload

        Returns:
            JSONResponse: File upload result
        """
        await app.state.backend.receive_file(uid, file)

        return JSONResponse(content={
            "status": "success",
            "message": "File uploaded successfully"
        })

    @app.post("/prepare_file")
    @catch_errors(include_context=False)
    async def prepare_file(uid: str, filename: str):
        """File preparation interface.

        Prepare file for user session.

        Args:
            uid (str): Unique identifier for user session
            filename (str): Name of file to prepare

        Returns:
            JSONResponse: File preparation result
        """
        await app.state.backend.prepare_file(uid, filename)

        return JSONResponse(content={
            "status": "success",
            "message": "File prepare successfully"
        })


    @app.get("/server_url/{uid}/{filename}")
    @catch_errors(include_context=False)
    async def get_server_url(uid: str, filename: str):
        """
        Get server URL

        Args:
            uid (str): Session unique identifier
            filename (str): Filename

        Returns:
            JSONResponse: Response containing server URL
        """
        server_url = await app.state.backend.get_server_url(uid, filename)
        logger.debug(f'The response server url is {server_url}.')
        return JSONResponse(content={
            "status": "success",
            "message": "Get server URL successfully",
            "server_url": server_url,
        })

    @app.get("/files/{uid}/{filename}")
    @catch_errors(include_context=False)
    async def serve_file(uid: str, filename: str):
        """
        Provide file download

        Use secure file service method to ensure file is fully written before providing access, avoiding race conditions.

        Args:
            uid (str): Session unique identifier
            filename (str): Filename

        Returns:
            FileResponse: File download response
        """
        try:
            # Use secure file service method
            file_path = await app.state.backend.serve_file_safe(uid, filename)

            file_size = file_path.stat().st_size
            logger.debug(f"Serving file: {file_path}, size: {file_size} bytes")

            # Create FileResponse object
            response = FileResponse(str(file_path))

            # Return the FileResponse
            return response

        except FileNotFoundError as e:
            logger.error(f"File not found: {e}")
            raise FileNotFoundError(str(e))

        except RuntimeError as e:
            logger.error(f"File access error: {e}")
            raise RuntimeError(str(e))

        except Exception as e:
            logger.error(f"Unexpected error serving file: {e}")
            raise RuntimeError("Internal server error")

    @app.post("/update_file_map")
    @catch_errors(include_context=False)
    async def update_file_map_endpoint(uid: str, filename: str, source_url: str):
        """
        Update file mapping

        Args:
            uid (str): Session unique identifier
            filename (str): Filename
            source_url (str): Source URL

        Returns:
            JSONResponse: Update result
        """
        await app.state.backend.update_file_map(uid, filename, source_url)
        return JSONResponse(content={
            "status": "success",
            "message": f"Update file map for file {filename} successfully",
        })

    @app.post("/result")
    @catch_errors(include_context=False)
    async def get_result_files(uid: str = Body(...), filenames: List[str] = Body(default=[])):
        """
        Get result files

        Args:
            uid (str): Session unique identifier
            filenames (List[str]): Result filename list

        Returns:
            FileResponse: Result file ZIP package
        """
        logger.debug(f"uid: {uid}, filenames: {filenames}")

        # Check session validity
        if not app.state.backend.has_session(uid):
            raise SessionNotFoundError(uid)

        start_time = time.time()

        # Concurrently get all files
        await asyncio.gather(*[
            app.state.backend.get_result_file(uid, filename)
            for filename in filenames
        ])

        # Package processing
        zip_path = await app.state.backend.prepare_zip_files(uid, filenames)

        end_time = time.time()
        elapsed_time = end_time - start_time
        logger.debug(f"UserBackend prepare return file duration time: {elapsed_time:.3f}s")

        return FileResponse(
            zip_path,
            filename=f"{uid}_results.zip",
            media_type="application/zip"
        )

    @app.post("/tool_invoke")
    @catch_errors(include_context=False)  # Can control context as needed
    @log_execution_time(level=logging.INFO)
    async def tool_invoke(payload: Dict[str, Any] = Body(...)):
        """Tool invocation interface"""
        validation_errors = {}

        # Check uid
        uid = payload.get('uid')
        if not uid:
            validation_errors['uid'] = 'uid can not be empty.'

        # Check tool_name
        tool_name = payload.get('tool_name')
        if not tool_name:
            validation_errors['tool_name'] = 'tool_name can not be empty.'

        # If validation errors exist, throw RequestValidationError
        if validation_errors:
            raise RequestValidationError(
                errors=validation_errors,
                location="body"
            )

        params = payload.get('params', {})

        logger.debug(f"uid: {uid}, tool_name: {tool_name}, params: {params}")

        result = await app.state.backend.tool_invoke(uid, tool_name, params)
        return result

    @app.post("/end_session")
    @catch_errors(include_context=False)
    async def end_session(uid: str):
        """
        End user session

        Args:
            uid (str): Session unique identifier

        Returns:
            JSONResponse: Session end result
        """
        await app.state.backend.cleanup_session(uid)
        return JSONResponse(content={
            "status": "success",
            "message": f"Session {uid} cleanup successfully",
        })

    @app.post("/end_all_sessions")
    @catch_errors(include_context=False)
    async def end_all_sessions():
        """
        End all sessions

        Returns:
            JSONResponse: All sessions end result
        """
        await app.state.backend.cleanup_all_sessions()
        return JSONResponse(content={
            "status": "success",
            "message": "All sessions cleanup successfully",
        })

    @app.post("/clean_cluster")
    @catch_errors()
    async def clean_cluster() -> JSONResponse:
        """API endpoint for cleaning up all client sessions in cluster and notifying all related servers to clean up sessions.

        Call backend.clean_cluster to execute cluster cleanup tasks, if errors occur,
        catch exceptions and convert to appropriate HTTP response.

        Returns:
            JSONResponse: Response indicating cluster cleanup status.

        Raises:
            HTTPException: 500 due to internal errors.
        """
        await app.state.backend.clean_cluster()
        return JSONResponse(content={
            "status": "success",
            "message": "Cluster cleanup successfully"
        })